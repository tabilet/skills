"""Disposable current Markdown projection. No project writes or task selection."""
from __future__ import annotations

import functools
import hashlib
import importlib.machinery
import importlib.util
import contextlib
import pathlib
import os
import posixpath
import re
import sqlite3
import stat
import subprocess
import uuid

import tabilet_audit as audit_storage
from tabilet_audit import AuditError, atomic, canonical_json, ensure_workspace, records, strict_json_loads, utc_now, pagination

MAX_BYTES = 4 * 1024 * 1024
ARCHIVE = re.compile(r'archive-([A-Z](?:0[1-9]|[1-9][0-9]))\.md$')
EVOLUTION = re.compile(r'(prompt|result)-v([1-9][0-9]*)\.md$')
TABLES = ('index_documents','index_sections','index_milestones','index_tasks','index_relationships','index_search')
EXPLORER_TABLES = ('index_milestone_projection','index_task_dependencies')
DERIVED_TABLES = TABLES + EXPLORER_TABLES
TOOLKIT_INTERFACE = 4
# The index uses the runner's row, status-note and journal parsers.
# `check_toolkit` refuses a runner that declares another value.
PARSER_INTERFACE = 5
INDEX_PROJECTION = 'v14'
EXTERNAL_DEPENDENCIES_SCHEMA = 'tabilet.index.external-dependencies/v1'


@functools.lru_cache(maxsize=1)
def parser():
    """Use the shipped runner's pure parsers without invoking its main loop."""
    path = pathlib.Path(__file__).with_name('tackle-memory-bank-api-loop')
    loader = importlib.machinery.SourceFileLoader('_tabilet_markdown_parser', str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


# Reuse the standalone parser's canonical record grammar.
STATUS = parser().STATUS_NAME


def layout_check(root):
    legacy = ('GOAL.md','memory-bank','evolution','docs/history')
    if any((root/name).exists() or (root/name).is_symlink() for name in legacy) or list((root/'docs').glob('archive-[A-Z][0-9][0-9].md')):
        raise AuditError('v1.5.0 or mixed layout: preview and apply migrate-v1.5-to-v2.py PROJECT first')


def no_symlinks(root, path):
    if not path.is_relative_to(root):
        raise AuditError('source escapes project root')
    for item in (path, *path.parents):
        if item == root:
            break
        if item.is_symlink():
            raise AuditError(f'symlink source rejected: {item.relative_to(root)}')


def inventory(root):
    layout_check(root)
    found = {}
    fixed = {
        'tabilet/GOAL.md':'goal_protocol',
        'tabilet/stages.md':'stages',
        **{f'tabilet/memory-bank/{name}.md':name for name in ('product','architecture','tech-stack','lessons','milestone')},
        'tabilet/docs/history/index.md':'history_index',
        'tabilet/docs/history/knowledge.md':'knowledge_history',
        parser().HISTORY_CORRECTIONS:'history_corrections',
    }
    for name,kind in fixed.items():
        path=root/name
        no_symlinks(root,path)
        if path.exists():found[name]=kind
    def chapter_text(relative):
        return read_document(root, relative)[0]

    for stem in parser().CHAPTER_OWNERS:
        owner = f'tabilet/memory-bank/{stem}.md'
        if owner in found:
            try:
                chapters = parser().chapter_files(owner, chapter_text(owner), chapter_text)
            except ValueError as exc:
                raise AuditError(str(exc)) from exc
            for row in chapters:
                found[row['path']] = stem
    history_index = 'tabilet/docs/history/index.md'
    if history_index in found:
        index_text, _, _ = read_document(root, history_index)
        try:
            declarations = parser().literal_span_declarations(index_text)
        except ValueError as exc:
            raise AuditError(str(exc)) from exc
        for name in declarations:
            relative = 'tabilet/docs/history/' + name
            no_symlinks(root, root/relative)
            found[relative] = 'literal_history'
    for path in parser().journal_segment_files(root/'tabilet/docs/history'):
        no_symlinks(root,path)
        found[path.relative_to(root).as_posix()]='knowledge_history'
    for directory,pattern,validator,kind in (
        ('tabilet/memory-bank','status-*.md',STATUS,'active_status'),
        ('tabilet/docs/history','status-*.md',STATUS,'history_status'),
        *[(directory, prefix+'-*.md', STATUS, kind)
          for directory, kind in (('tabilet/memory-bank','active_status'), ('tabilet/docs/history','history_status'))
          for prefix in ('amend','option')],
        ('tabilet/docs','archive-*.md',ARCHIVE,'context_archive'),
        ('tabilet/evolution','*.md',EVOLUTION,'evolution'),
    ):
        base=root/directory
        no_symlinks(root,base)
        for path in sorted(base.glob(pattern)):
            no_symlinks(root,path)
            match=validator.fullmatch(path.name)
            if not match:
                if kind=='evolution' and not path.name.startswith(('prompt-v','result-v')):continue
                raise AuditError(f'invalid declared filename: {path.relative_to(root)}')
            found[str(path.relative_to(root))]=('evolution_'+match[1]) if kind=='evolution' else kind
    if not found:
        raise AuditError('no declared v2 Markdown sources found')
    return dict(sorted(found.items()))


def signature(info, *, cross_api=False):
    # Windows CPython 3.12+ stat(path) exposes creation time as ctime, while
    # fstat(fd) can expose change time. Compare birthtime across APIs, retaining
    # ctime for same-API mutation checks and on POSIX. Older Windows Python
    # lacks birthtime_ns and uses creation time as ctime in both APIs.
    timestamp = (getattr(info, 'st_birthtime_ns', info.st_ctime_ns)
                 if cross_api and os.name == 'nt' else info.st_ctime_ns)
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,timestamp


def read_document(root, relative):
    path=root/relative
    no_symlinks(root,path)
    before=path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size>MAX_BYTES:
        raise AuditError(f'not a bounded regular Markdown file: {relative}')
    descriptor=os.open(path,os.O_RDONLY | getattr(os,'O_NOFOLLOW',0) | getattr(os,'O_NONBLOCK',0))
    with os.fdopen(descriptor,'rb') as source:
        opened=os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode) or signature(opened,cross_api=True)!=signature(before,cross_api=True):
            raise AuditError(f'source changed before read: {relative}')
        data=source.read(MAX_BYTES+1)
    after=path.stat()
    no_symlinks(root,path)
    if len(data)>MAX_BYTES or signature(before)!=signature(after):
        raise AuditError(f'source changed during read: {relative}')
    return data.decode('utf-8'),hashlib.sha256(data).hexdigest(),after


def git_context(root):
    def git(*args):
        try:
            proc=parser().git_local(list(args),root,timeout=10)
            return proc.stdout.strip() if proc.returncode==0 else None
        except (OSError,subprocess.TimeoutExpired):return None
    return {'git_head':git('rev-parse','HEAD'),'branch':git('symbolic-ref','--short','-q','HEAD')}


def headings(text):
    lines=text.splitlines()
    found=[]
    used={}
    for line,value in parser().unfenced_lines(text):
        match=re.match(r'^(#{1,6})\s+(.+?)\s*#*$',value)
        if not match:continue
        title=match[2]
        explicit=re.search(r'\{#([^}]+)\}',title)
        anchor=explicit[1] if explicit else re.sub(r'[^\w -]','',title.lower()).replace(' ','-')
        occurrence=used.get(anchor,0);used[anchor]=occurrence+1
        if occurrence:anchor+=f'-{occurrence}'
        found.append((line,len(match[1]),title,anchor))
    for i,(line,level,title,anchor) in enumerate(found):
        end=next((r[0]-1 for r in found[i+1:] if r[1]<=level),len(lines))
        yield {'line':line,'end_line':end,'heading':title,'anchor':anchor,'text':'\n'.join(lines[line-1:end])}


def external_milestone_links(text, source_path):
    """Find sibling retirement links relative to a record's original source."""
    found={}
    for link in re.finditer(r'\]\(([^\s)]+)',text):
        href=link[1].split('#',1)[0]
        if '://' in href or href.startswith('/'):
            continue
        resolved=posixpath.normpath(posixpath.join(posixpath.dirname(source_path),href))
        parts=pathlib.PurePosixPath(resolved).parts
        if (len(parts)<6 or parts[0]!='..'
                or parts[-4:-1]!=('tabilet','docs','history')):
            continue
        match=STATUS.fullmatch(parts[-1])
        if match:
            found.setdefault(match[1],set()).add(parts[-5])
    return {identity:next(iter(packages)) for identity,packages in found.items()
            if len(packages)==1}


def external_dependencies(value):
    """Validate explicit, hash-bound historical lookup corrections."""
    if (not isinstance(value,dict) or set(value)!={'schema','references'}
            or value['schema']!=EXTERNAL_DEPENDENCIES_SCHEMA
            or not isinstance(value['references'],list) or len(value['references'])>10000):
        raise AuditError('invalid external dependencies: expected schema and bounded references list')
    seen=set()
    for reference in value['references']:
        if not isinstance(reference,dict) or set(reference)!={'source_path','source_sha256','dependency_id','package'}:
            raise AuditError('invalid external dependency reference fields')
        path=reference['source_path'];digest=reference['source_sha256']
        target=reference['dependency_id'];package=reference['package']
        if (not isinstance(path,str)
                or pathlib.PurePosixPath(path).parent != pathlib.PurePosixPath('tabilet/docs/history')
                or not STATUS.fullmatch(pathlib.PurePosixPath(path).name)
                or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest)
                or not isinstance(target,str) or not re.fullmatch(parser().MILESTONE_ID, target)
                or not isinstance(package,str) or len(package)>128
                or not re.fullmatch(r'[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*',package)):
            raise AuditError('invalid external dependency path, hash, milestone ID or package')
        key=(path,target)
        if key in seen:
            raise AuditError('duplicate external dependency reference')
        seen.add(key)
    return value


def read_external_dependencies(path):
    descriptor=os.open(pathlib.Path(path).expanduser(),os.O_RDONLY | getattr(os,'O_NOFOLLOW',0) | getattr(os,'O_NONBLOCK',0))
    with os.fdopen(descriptor,'rb') as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise AuditError('external dependencies must be a bounded regular JSON file')
        data=source.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise AuditError('external dependencies file exceeds index input limit')
    return external_dependencies(strict_json_loads(data))


def apply_external_dependencies(documents, parsed, mapping):
    """Change only derived retired-record edges, never acceptance or sources."""
    diagnostics=[]
    for reference in mapping['references']:
        path=reference['source_path'];doc=documents.get(path)
        if (not doc or doc['kind']!='history_status'
                or doc['sha256']!=reference['source_sha256']):
            diagnostics.append(f'{path}: stale external dependency mapping: {reference["dependency_id"]}')
            continue
        identity=STATUS.fullmatch(pathlib.PurePosixPath(path).name)[1]
        local='milestone:'+reference['dependency_id']
        external=f'external:{reference["package"]}:{reference["dependency_id"]}'
        matched=False
        for relation in parsed[path]['index_relationships']:
            if relation['source']!='milestone:'+identity or relation['relation']!='depends_on':
                continue
            target=relation['target']
            if target==local or target==external:
                relation['target']=external
                matched=True
            elif target.startswith('external:') and target.rsplit(':',1)[-1]==reference['dependency_id']:
                raise AuditError(f'{path}: external dependency mapping conflicts with named owner')
        if not matched:
            raise AuditError(f'{path}: mapped external dependency is not declared: {reference["dependency_id"]}')
    return diagnostics


def retired_record_for_index(text, name, corrections=None):
    """Use the runner's shared literal historical reader for lookup."""
    try:
        record = parser().historical_record(text, name, (corrections or {}).get('tabilet/docs/history/' + name))
    except ValueError as exc:
        raise ValueError(f'{name}: {exc}') from exc
    offsets = {'## Status record': record['offsets']['status'],
               '## Milestone specification': record['offsets']['specification']}
    return record, offsets


def parse_document(path,kind,text,digest,corrections=None):
    p=parser()
    parsed={table:[] for table in DERIVED_TABLES if table!='index_documents'}
    parsed['index_sections']=list(headings(text))
    parsed['index_search'].append(dict(line=1,kind=kind,milestone_id=None,state=None,text=text))
    chapter = path.startswith('docs/') and kind in p.CHAPTER_OWNERS
    for section in parsed['index_sections']:
        match = not chapter and kind != 'literal_history' and re.match(r'('+p.MILESTONE_ID+r')(?:\s|$)', section['heading'])
        parsed['index_search'].append(dict(line=section['line'],kind=kind if chapter else 'section',milestone_id=match[1] if match else None,state=None,text=section['text']))
    if chapter or kind in ('history_corrections', 'literal_history'):
        return parsed
    if kind == 'stages':
        # Stages describe future intent. Their prose cannot create executable
        # milestone dependencies or task-readiness edges.
        return parsed
    identity=None
    status=text
    offset=0
    specification_offset=0
    source_path=path
    legacy_completion_lines = set()
    literal_task_lines = {}
    if kind in ('active_status','history_status'):
        identity=STATUS.fullmatch(pathlib.Path(path).name)[1]
        meta={}
        specification=None
        if kind=='history_status':
            record, offsets = retired_record_for_index(text, pathlib.Path(path).name, corrections)
            meta=dict(record['metadata']);status=record['task_status'];specification=record['specification']
            if record['blockers']:meta['Review']='unverified'
            source_path=meta['Source status']
            offset = offsets['## Status record']
            specification_offset = offsets['## Milestone specification']
            legacy_completion_lines = set(record['legacy_completion_lines'])
            literal_lines = record['status'].splitlines()
            literal_task_lines = {n: literal_lines[n - 1] for n in
                                  legacy_completion_lines | set(record['marker_spelling_lines'])}
        if kind == 'active_status' and not pathlib.Path(path).name.startswith('status-'):
            specification = status
        # A frozen retired record is read as released v2.23.0 read it: a non-task
        # table with a marker in its first column does not invalidate it.
        problems=p.status_marker_problems(status, first_column=kind != 'history_status')
        rows=p.status_task_rows(status)
        if problems or (not rows and not pathlib.Path(path).name.startswith('option-')):raise AuditError(f'{path}: invalid task table: {problems or "no rows"}')
        parsed['index_milestones'].append(dict(milestone_id=identity,lifecycle='retired' if meta else 'active',
            line=1,specification=specification,outcome=meta.get('Outcome'),review=meta.get('Review')))
        parsed['index_milestone_projection'].append(dict(
            milestone_id=identity, display_order=None, summary=None,
            acceptance_text=specification, review_evidence=meta.get('Review'),
            closure_state=meta.get('Outcome'), source_line=1, source_sha256=digest,
        ))
        if not pathlib.Path(path).name.startswith('status-'):
            parent = identity.split('-')[0]
            parsed['index_relationships'].append(dict(line=1, source='milestone:'+identity,
                relation='parent', target='milestone:'+parent))
        all_rows=p.table_rows(status)
        for row in rows:
            headers=[]
            row_index=next((i for i,item in enumerate(all_rows) if item['line']==row['line']), None)
            if row_index is not None:
                table_start=row_index
                while (table_start > 0
                       and all_rows[table_start - 1]['line'] == all_rows[table_start]['line'] - 1):
                    table_start -= 1
                if table_start + 1 <= row_index:
                    header=all_rows[table_start]
                    separator=all_rows[table_start + 1]
                else:
                    header=separator=None
                if (header and separator
                        and separator['line'] == header['line'] + 1
                        and all(re.fullmatch(r':?-+:?', cell) for cell in separator['cells'])):
                    headers=header['cells']
            explicit=None
            for i,header in enumerate(headers):
                if header.lower() in ('id','task id') and i<len(row['cells']):explicit=row['cells'][i]
            # Ledgers with Item/State/Notes columns keep the permanent task ID
            # at the beginning of the item label instead of a separate ID
            # column. Never assign a label naming a different milestone.
            if explicit is None and headers and headers[0].strip().lower() == 'item':
                embedded = re.match(r'^('+p.MILESTONE_ID+r')\.([1-9][0-9]*)(?=\s|:|—|–|-|$)', row['item'])
                if embedded and embedded[1] == identity:
                    explicit = embedded[0]
            notes = ' | '.join(p.status_notes(row))
            parsed['index_tasks'].append(dict(sha256=digest,line=row['line']+offset,milestone_id=identity,
                label=row['item'],state=row['state'],notes=notes,explicit_id=explicit))
            parsed['index_search'].append(dict(line=row['line']+offset,kind='task',milestone_id=identity,
                state=row['state'],text=literal_task_lines.get(row['line'], ' | '.join(row['cells']))))
            # Explicit task IDs are scoped by their milestone. Keep that scope
            # in the disposable dependency key so two milestones may both use
            # conventional IDs such as T01 without colliding in SQLite.
            task_key=f'{identity}/{explicit}' if explicit else f'{path}#{row["line"]+offset}'
            for target,reason in task_dependencies(notes):
                target_milestone, target_id = dependency_target(target)
                parsed['index_task_dependencies'].append(dict(
                    source_key=task_key, source_sha256=digest, source_line=row['line']+offset,
                    milestone_id=identity, target_key=target,
                    target_milestone_id=target_milestone, target_explicit_id=target_id,
                    relationship='depends_on', reason=reason,
                ))
    if kind == 'milestone':
        order=0
        for section in parsed['index_sections']:
            if not text.splitlines()[section['line']-1].startswith('## '):
                continue
            match=re.match(r'('+p.MILESTONE_ID+r')(?:\s|$)',section['heading'])
            if not match:continue
            order += 1
            body=section['text'].splitlines()[1:]
            summary=next((line.strip() for line in body if line.strip() and not line.lstrip().startswith('#')), None)
            acceptance=next((line.strip() for line in body if re.match(r'\*\*(?:Acceptance|Accept)\b',line,re.I)), None)
            parsed['index_milestone_projection'].append(dict(
                milestone_id=match[1], display_order=order, summary=summary,
                acceptance_text=acceptance, review_evidence=None, closure_state=None,
                source_line=section['line'], source_sha256=digest,
            ))
    relation_lines = list(p.unfenced_lines(text))
    if kind == 'history_status':
        relation_lines = [(n + specification_offset, value) for n, value in p.unfenced_lines(specification)]
        recovered_source = record['sources'].get('specification')
        if recovered_source and recovered_source['path'] != path:
            # A Git source range is not a physical line in the frozen container.
            # Point derived relationships at their owning record, and expose
            # the actual source identity with the recovered searchable text.
            relation_lines = [(1, value) for _, value in p.unfenced_lines(specification)]
            origin = f"{recovered_source['commit']}:{recovered_source['path']}:{recovered_source['start_line']}-{recovered_source['end_line']}"
            parsed['index_search'].append(dict(line=1,kind='recovered_specification',milestone_id=identity,
                state=None,text='Recovered source ' + origin + '\n' + specification))
        relation_lines += [(n + offset, value) for n, value in p.unfenced_lines(status)]
    external_links=external_milestone_links(text,source_path)
    current_identity=identity
    seen_relations=set()
    for line,value in relation_lines:
        section_id=re.match(r'## ('+p.MILESTONE_ID+r')(?:\s|$)',value)
        if kind=='milestone' and section_id:current_identity=section_id[1]
        # Task-table notes have their own dependency grammar and scope. They
        # cannot create a milestone edge merely by naming an ID in prose.
        if value.startswith('|'):
            continue
        dependency=re.match(r'\s*(?:[-*+]\s+)?(?:\*\*)?(Dependencies|Depends on|Successor|Supersedes)[.:]*(?:\*\*)?\s*:?\s*(.+)',value,re.I)
        if dependency:
            relation='depends_on' if dependency[1].lower().startswith('depend') else 'supersedes' if dependency[1].lower()=='supersedes' else 'successor'
            source=('milestone:'+current_identity) if current_identity else path
            if kind=='context_archive':source='archive:'+ARCHIVE.fullmatch(pathlib.Path(path).name)[1]
            line_targets=set()
            for target_match in re.finditer(r'(?<![A-Za-z0-9_])'+p.MILESTONE_ID+r'(?![A-Za-z0-9_-])',dependency[2]):
                target=target_match[0]
                if target in line_targets:
                    continue
                line_targets.add(target)
                package=external_links.get(target)
                package_named=package and re.search(
                    r'(?i)(?:^|[^\w-])'+re.escape(package)+r'\s+$',
                    dependency[2][:target_match.start()])
                if kind=='context_archive':
                    target_key='archive:'+target
                elif package_named:
                    target_key=f'external:{package}:{target}'
                else:
                    target_key='milestone:'+target
                edge=(source,relation,target_key)
                if edge not in seen_relations:
                    parsed['index_relationships'].append(dict(line=line,source=source,relation=relation,target=edge[2]))
                    seen_relations.add(edge)
    if kind.startswith('evolution_'):
        match=EVOLUTION.fullmatch(pathlib.Path(path).name)
        counterpart = 'result' if match[1] == 'prompt' else 'prompt'
        parsed['index_relationships'].append(dict(line=1,source=path,relation='evolution_pair',target=f'tabilet/evolution/{counterpart}-v{match[2]}.md'))
    return parsed


def dependency_target(value):
    """Return an explicit target ID without treating ordinary prose as a relation."""
    value=value.strip().strip('`[]()')
    match=re.fullmatch(r'('+parser().MILESTONE_ID+r')/([A-Za-z0-9][A-Za-z0-9_.:-]*)',value)
    if match:return match[1],match[2]
    match=re.fullmatch(r'('+parser().MILESTONE_ID+r')\.([1-9][0-9]*)',value)
    if match:return match[1],match[0]
    return None,value


def task_dependencies(notes):
    """Read only labelled dependency clauses from a task row's notes."""
    found=[]
    for match in re.finditer(r'(?i)\b(?:depends on|dependency|blocked by)\s*:\s*([^|;]+)',notes):
        reason=match.group(0).split(':',1)[0].strip().lower()
        # Preserve unrecognised wording as evidence; only a complete ID may
        # resolve to a task. Never split prose into accidental ID fragments.
        values=[value.strip().strip('`[]() ') for value in match.group(1).split(',')]
        found.extend((value,reason) for value in values if value)
    unique=[]; seen=set()
    for target,reason in found:
        if target not in seen:
            unique.append((target,reason));seen.add(target)
    return unique


def missing_specification_message(identity, documents, parsed):
    """Explain a missing root specification in terms of the required heading level."""
    message=f"active status missing specification: {identity}: expected a '## {identity} …' heading in milestone.md"
    p=parser()
    for path,doc in documents.items():
        if doc['kind']!='milestone':continue
        lines=doc['text'].splitlines()
        for section in parsed[path]['index_sections']:
            line=lines[section['line']-1]
            match=re.match(r'('+p.MILESTONE_ID+r')(?:\s|$)',section['heading'])
            if match and match[1]==identity and not line.startswith('## '):
                return message+f"; found '{line.strip()}' at {path}:{section['line']}, but only level-2 headings are indexed"
    return message


def validate_projection(documents, parsed, corrections=None):
    if set(corrections or {}) - set(documents):
        raise AuditError('history correction refers to a missing record')
    """Cross-file identity/retirement checks; terminal states are never acceptance."""
    milestones={};diagnostics=[]
    specs={}; milestone_paths={}; family_documents={}
    p=parser()
    declarations = p.literal_span_declarations(documents.get('tabilet/docs/history/index.md', {}).get('text', ''))
    expected = {'tabilet/docs/history/' + name: digest for name, digest in declarations.items()}
    observed = {path: doc['sha256'] for path, doc in documents.items() if doc['kind'] == 'literal_history'}
    if observed != expected:
        raise AuditError('literal-span inventory or record digest mismatch')
    journal_root = 'tabilet/docs/history/knowledge.md'
    segment_names = [pathlib.PurePosixPath(path).name for path, doc in documents.items()
                     if doc['kind'] == 'knowledge_history' and path != journal_root]
    problems = p.journal_directory_problems(documents.get(journal_root, {}).get('text', ''), segment_names)
    if problems:
        raise AuditError('; '.join(problems))
    for path,doc in documents.items():
        if doc['kind']=='milestone':
            for section in parsed[path]['index_sections']:
                if not doc['text'].splitlines()[section['line']-1].startswith('## '):
                    continue
                match=re.match(r'('+p.MILESTONE_ID+r')(?:\s|$)',section['heading'])
                if match:
                    if match[1] in specs:raise AuditError(f'duplicate milestone specification: {match[1]}')
                    specs[match[1]]=section['text']
        for milestone in parsed[path]['index_milestones']:
            identity=milestone['milestone_id']
            if identity in milestones:raise AuditError(f'duplicate active/retired milestone: {identity}')
            milestones[identity]=milestone
            milestone_paths[identity]=path
            name=pathlib.Path(path).name
            family_documents[name]=(retired_record_for_index(doc['text'], name, corrections)[0]['task_status']
                                    if doc['kind']=='history_status' else doc['text'])
            if doc['kind']=='active_status' and not name.startswith('status-'):
                if identity in specs:raise AuditError(f'duplicate child specification: {identity}')
                specs[identity]=doc['text']
    _, family_problems=p.family_metadata(family_documents)
    if family_problems:raise AuditError('; '.join(family_problems))
    history=documents.get('tabilet/docs/history/index.md',{}).get('text','')
    history_rows={}
    for row in p.historical_index_rows(history):
        identity=row['cells'][0]
        if identity in history_rows:raise AuditError(f'duplicate history index ID: {identity}')
        history_rows[identity]=p.historical_index_cells(row['cells'])
    for identity,milestone in milestones.items():
        if milestone['lifecycle']=='active':
            if identity not in specs:raise AuditError(missing_specification_message(identity,documents,parsed))
            milestone['specification']=specs[identity]
        else:
            if identity in specs:raise AuditError(f'retired specification remains active: {identity}')
            cells=history_rows.get(identity,[])
            path=milestone_paths[identity]
            record, offsets = retired_record_for_index(documents[path]['text'], pathlib.Path(path).name, corrections)
            meta = record['metadata']
            diagnostics.extend(f'{path}: {problem}' for problem in record['blockers']
                               if problem != 'historical `[x]` markers are lookup only')
            diagnostics.extend(f'{path}: warning: {warning}' for warning in record.get('warnings', []))
            if len(cells)!=5 or cells[1:3]!=[meta['Outcome'],meta['Retired']] or not re.fullmatch(r'\[[^\]]+\]\('+re.escape(pathlib.Path(path).name)+r'\)',cells[3]):
                raise AuditError(f'missing or inconsistent history index entry: {identity}')
            for legacy_line in record['legacy_completion_lines']:
                line = legacy_line + offsets['## Status record']
                diagnostics.append(f'{path}:{line}: historical `[x]` completion marker '
                                   'indexed as completed for a completed, passed-review '
                                   'retired record; source preserved, lookup only')
            for task in p.status_rows(record['status']):
                if task['state'] in {'pending','in_progress','blocked'}:
                    line = task['line'] + offsets['## Status record']
                    diagnostics.append(f'{path}:{line}: retired task retains {task["state"]} '
                                       'marker; frozen evidence only, not executable or accepted '
                                       'as a completed dependency')
    # A current milestone specification is the maintained source for display
    # order, summary, and acceptance.  Status records still own task state and
    # retired envelopes still own closure evidence, so discard the duplicate
    # status-side projection when a specification exists.
    for path,parts in parsed.items():
        if path not in parsed or not isinstance(parts, dict):
            continue
        if path.endswith('/milestone.md'):
            continue
        parts['index_milestone_projection']=[
            row for row in parts['index_milestone_projection']
            if row['milestone_id'] not in specs or not pathlib.Path(path).name.startswith('status-')
        ]
    for path,parts in parsed.items():
        if path.endswith('/milestone.md'):
            continue
        for row in parts['index_milestone_projection']:
            row['closure_state']=row.get('closure_state') or milestones[row['milestone_id']].get('lifecycle')
    # A milestone declaration may be repeated in its specification and status
    # prose. Keep one graph edge while preserving the first source location.
    seen_edges=set()
    for path in sorted(parsed):
        unique=[]
        for row in parsed[path]['index_relationships']:
            edge=(row['source'],row['relation'],row['target'])
            if edge not in seen_edges:
                unique.append(row);seen_edges.add(edge)
        parsed[path]['index_relationships']=unique
    for identity in set(specs)|set(history_rows):
        if identity not in milestones:raise AuditError(f'milestone has no status record: {identity}')
    for path,doc in documents.items():
        if doc['kind'] == 'context_archive':
            fields = dict(re.findall(r'^\*\*(Context|Baseline|Coverage)\.\*\* (.+)$', doc['text'], re.M))
            baseline = fields.get('Baseline', '').strip('`')
            if (not fields.get('Context') or fields.get('Coverage') != 'verified'
                    or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64}|unversioned)', baseline)):
                diagnostics.append(f'{path}: archive provenance is incomplete or unverified; text lookup only')
    for path,parts in parsed.items():
        for relation in parts['index_relationships']:
            target=relation['target']
            exists=target in documents
            if target.startswith('milestone:'):exists=target[10:] in milestones
            if target.startswith('archive:'):exists=f'tabilet/docs/archive-{target[8:]}.md' in documents
            if target.startswith('external:'):exists=True
            if not exists:diagnostics.append(f'{path}:{relation["line"]}: unresolved {relation["relation"]}: {target}')
    return diagnostics


def ensure_fts(connection):
    try:
        connection.execute('CREATE VIRTUAL TABLE IF NOT EXISTS index_fts USING fts5(text)')
        return True
    except sqlite3.OperationalError as exc:
        if 'no such module' not in str(exc).lower():raise
        return False


@atomic
def publish(connection, workspace, documents, parsed, generation, context, attempted, diagnostics, force_literal=False, *, root, paths, stats, external_mapping=None, expected_external_mapping=None):
    current_mapping=connection.execute('SELECT value FROM schema_meta WHERE key=?',
                                       (f'index_external_dependencies:{workspace}',)).fetchone()
    if current_mapping!=expected_external_mapping:
        raise AuditError('external dependency mappings changed during refresh')
    if inventory(root)!=paths or git_context(root)!=context:
        raise AuditError("source inventory or Git context changed during refresh")
    for path,expected in stats.items():
        no_symlinks(root,root/path)
        if signature((root/path).stat())!=expected:
            raise AuditError(f"source changed during refresh: {path}")
    fts=ensure_fts(connection) if not force_literal else False
    old_fts=connection.execute("SELECT 1 FROM sqlite_master WHERE name='index_fts'").fetchone()
    if old_fts:
        connection.execute('DELETE FROM index_fts WHERE rowid IN (SELECT search_id FROM index_search WHERE workspace_id=?)',(workspace,))
    for table in DERIVED_TABLES:connection.execute(f'DELETE FROM {table} WHERE workspace_id=?',(workspace,))
    for path,doc in documents.items():
        connection.execute('INSERT INTO index_documents VALUES (?,?,?,?,?,?,?)',(workspace,path,doc['kind'],doc['sha256'],doc['mtime_ns'],doc['size'],doc['text']))
        for table,items in parsed[path].items():
            for item in items:
                values={'workspace_id':workspace,'path':path,**item}
                columns=','.join(values)
                cursor=connection.execute(f'INSERT INTO {table} ({columns}) VALUES ({",".join("?" for _ in values)})',tuple(values.values()))
                if table=='index_search' and fts:connection.execute('INSERT INTO index_fts(rowid,text) VALUES (?,?)',(cursor.lastrowid,item['text']))
    connection.execute('INSERT OR REPLACE INTO index_state VALUES (?,?,?,?,?,?,?,?,?)',
        (workspace,generation,utc_now(),context['git_head'],context['branch'],1,attempted,canonical_json(diagnostics),'fts5' if fts else 'literal'))
    # A v2 database may already contain index_documents but none of the SQL9
    # explorer projections. Record readiness only after this publish has filled
    # the complete derived projection.
    connection.execute(
        "INSERT OR REPLACE INTO schema_meta(key,value) VALUES (?, ?)",
        (f'index_projection:{workspace}',INDEX_PROJECTION),
    )
    if external_mapping is not None:
        key=f'index_external_dependencies:{workspace}'
        if external_mapping['references']:
            connection.execute('INSERT OR REPLACE INTO schema_meta(key,value) VALUES (?,?)',
                               (key,canonical_json(external_mapping)))
        else:
            connection.execute('DELETE FROM schema_meta WHERE key=?',(key,))


def sync(connection, project_root, *, rebuild=False, force_literal=False, dependency_map=None):
    root=pathlib.Path(project_root).expanduser().resolve()
    context=git_context(root)
    existing=connection.execute('SELECT workspace_id FROM workspaces WHERE project_root=?',(str(root),)).fetchone()
    # A new legacy project must fail before registering a workspace. Existing
    # workspaces record the failed refresh while retaining their last generation.
    if not existing:
        layout_check(root)
    audit_storage.bind_project(connection, root)
    workspace=existing[0] if existing else ensure_workspace(connection,root,branch=context['branch'])
    attempted=utc_now()
    try:
        layout_check(root)
        mapping_update=external_dependencies(dependency_map) if dependency_map is not None else None
        saved=connection.execute('SELECT value FROM schema_meta WHERE key=?',
                                 (f'index_external_dependencies:{workspace}',)).fetchone()
        mapping=mapping_update
        if mapping is None and saved:
            mapping=external_dependencies(strict_json_loads(saved[0]))
        # Replacing/clearing corrections must reconstruct original edges,
        # including those previously cached after applying another mapping.
        rebuild=rebuild or mapping_update is not None
        paths=inventory(root)
        documents={};parsed={};stats={};diagnostics=[]
        previous={r['path']:r for r in records(connection,'SELECT * FROM index_documents WHERE workspace_id=?',(workspace,))}
        projection = connection.execute(
            "SELECT value FROM schema_meta WHERE key=?",
            (f'index_projection:{workspace}',),
        ).fetchone()
        projection_ready = projection == (INDEX_PROJECTION,)
        corrections, new_correction = parser().read_history_corrections(root)
        correction_path = parser().HISTORY_CORRECTIONS
        old_correction = previous.get(correction_path, {}).get('sha256')
        rebuild = rebuild or old_correction != new_correction
        for path,kind in paths.items():
            text,digest,info=read_document(root,path)
            if path == correction_path and digest != new_correction:
                raise AuditError('history corrections changed during index scan')
            stats[path]=signature(info)
            documents[path]=dict(kind=kind,sha256=digest,mtime_ns=info.st_mtime_ns,size=info.st_size,text=text)
            old=previous.get(path)
            if old and old['sha256']!=digest and (kind=='history_status' or kind.startswith('evolution_') or (kind=='context_archive' and '**Coverage.** verified' in old['text'])):
                diagnostics.append(f'{path}: frozen source changed since indexed observation')
            if old and old['sha256']==digest and not rebuild and projection_ready:
                parts={}
                for table in DERIVED_TABLES[1:]:
                    parts[table]=[{k:v for k,v in row.items() if k not in ('workspace_id','path','search_id')} for row in records(connection,f'SELECT * FROM {table} WHERE workspace_id=? AND path=?',(workspace,path))]
                parsed[path]=parts
            else:parsed[path]=parse_document(path,kind,text,digest,corrections)
        for path, old in previous.items():
            if old['kind'] == 'literal_history' and documents.get(path, {}).get('sha256') != old['sha256']:
                diagnostics.append(f'{path}: frozen literal-span record changed or declaration removed since indexed observation')
            if path.startswith('tabilet/docs/history/knowledge/') and old['kind'] == 'knowledge_history':
                current = documents.get(path)
                if current is None or not current['text'].startswith(old['text']):
                    diagnostics.append(f'{path}: journal segment rewritten or removed since indexed observation')
        if mapping is not None:
            diagnostics.extend(apply_external_dependencies(documents,parsed,mapping))
        diagnostics.extend(validate_projection(documents,parsed,corrections))
        generation=str(uuid.uuid4())
        publish(connection,workspace,documents,parsed,generation,context,attempted,diagnostics,force_literal,root=root,paths=paths,stats=stats,external_mapping=mapping_update,expected_external_mapping=saved)
        return status(connection,workspace)
    except (OSError,ValueError,sqlite3.Error,AuditError) as exc:
        with connection:
            # A later successful refresh may already have published. Do not
            # let an earlier failed attempt mark that generation incomplete.
            connection.execute('INSERT INTO index_state(workspace_id,complete,last_attempt,diagnostics_json) VALUES (?,0,?,?) ON CONFLICT(workspace_id) DO UPDATE SET complete=0,last_attempt=excluded.last_attempt,diagnostics_json=excluded.diagnostics_json WHERE index_state.last_attempt IS NULL OR index_state.last_attempt<=excluded.last_attempt',
                (workspace,attempted,canonical_json([str(exc)])))
        raise AuditError(f'index refresh failed; previous generation retained: {exc}') from exc


def _reader_identity():
    reader = pathlib.Path(parser().__file__).resolve()
    identity = {'parser_interface': PARSER_INTERFACE, 'index_projection': INDEX_PROJECTION,
                'sha256': hashlib.sha256(reader.read_bytes()).hexdigest()}
    # A pilot can identify the stock base of this exact reader. Stock installs
    # without a manifest can still report the bytes they are using.
    try:
        manifest = strict_json_loads((reader.parent.parent / 'manifest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return identity
    if isinstance(manifest, dict) and manifest.get('schema') == 'tabilet.audit-toolkit-manifest/v1':
        pin = manifest.get('reader')
        if isinstance(pin, dict) and pin.get('sha256') == identity['sha256']:
            for field in ('base_release_tag', 'base_release_commit'):
                if isinstance(pin.get(field), str):
                    identity[field] = pin[field]
    return identity


def status(connection, workspace, *, project_root=None):
    result = {'workspace_id': workspace, 'generation': None, 'complete': False}
    if connection is not None:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='index_state'").fetchone():
            result['diagnostic'] = 'index requires writer migration and explicit sync'
        elif workspace is not None:
            rows = records(connection, 'SELECT * FROM index_state WHERE workspace_id=?', (workspace,))
            if rows:
                result = rows[0]
                result['diagnostics'] = strict_json_loads(result.pop('diagnostics_json'))
                result['complete'] = bool(result['complete'])
                result['source_freshness'] = 'not_checked'
    if project_root is not None:
        head = git_context(project_root)['git_head']
        indexed_head = result.get('git_head')
        failed = bool(result.get('last_attempt') and not result['complete'])
        result.update(current_git_head=head,
                      head_mismatch=head != indexed_head if head and indexed_head else None,
                      refresh_failed=failed,
                      refresh_error=next(iter(result.get('diagnostics', [])), None) if failed else None,
                      reader=_reader_identity())
    return result


def health_warnings(info):
    warnings = []
    if info.get('refresh_failed'):
        reason = info.get('refresh_error') or 'no reason recorded'
        warnings.append(f'Index refresh failed. {reason}')
    if info.get('head_mismatch'):
        warnings.append(f'Stale index. Indexed HEAD {info["git_head"]} differs from current HEAD {info["current_git_head"]}.')
    return warnings


@contextlib.contextmanager
def read_snapshot(connection):
    """Keep index metadata and rows on one SQLite read snapshot."""
    owner = not connection.in_transaction
    if owner:
        connection.execute('BEGIN')
    try:
        yield
    finally:
        if owner:
            connection.rollback()


def _current_source_state(connection, workspace, root):
    """Compare the published inventory with live Markdown without writing."""
    if root is None:
        return 'not_checked', ['live project root is required for readiness']
    try:
        paths=inventory(root)
        indexed={row['path']:row['sha256'] for row in records(
            connection,'SELECT path,sha256 FROM index_documents WHERE workspace_id=?',(workspace,))}
        if set(paths) != set(indexed):
            return 'stale', ['declared Markdown inventory changed since refresh']
        for path in paths:
            _,digest,_=read_document(root,path)
            if digest != indexed[path]:
                return 'stale', [f'{path}: source changed since refresh']
    except (AuditError,OSError,ValueError) as exc:
        return 'unavailable', [f'live source validation failed: {exc}']
    return 'current', []


def _readiness(connection, workspace, project_root, info):
    """Return explained, read-only task readiness for the explorer To-do view.

    This function never chooses an execution owner and never changes source or
    audit data. Buckets explain indexed evidence and are not execution gates.
    """
    result={
        'workspace_id':workspace, 'index':info,
        'source_freshness':'not_checked', 'freshness_diagnostics':[],
        'resume':[], 'ready':[], 'waiting':[], 'blocked':[], 'needs_review':[], 'deferred_options':[],
    }
    if not info.get('generation'):
        result['needs_review'].append({'reason':info.get('diagnostic','index has no published generation')})
        return result
    required_tables = {'index_milestones', 'index_tasks', 'index_task_dependencies'}
    present_tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing_tables = sorted(required_tables - present_tables)
    if missing_tables:
        result['needs_review'].append({'reason':'index schema needs an explicit refresh after audit migration', 'missing_tables':missing_tables})
        return result
    freshness,problems=_current_source_state(connection,workspace,project_root)
    result['source_freshness']=freshness;result['freshness_diagnostics']=problems
    diagnostics=list(info.get('diagnostics') or [])+problems
    milestones={row['milestone_id']:row for row in records(
        connection,"""SELECT milestone_id,lifecycle,path,line,outcome,review
                       FROM index_milestones WHERE workspace_id=?""",(workspace,))}
    tasks=records(connection,'SELECT * FROM index_tasks WHERE workspace_id=? ORDER BY path,line',(workspace,))
    result['deferred_options'] = [value for value in milestones.values()
        if value['lifecycle']=='active' and pathlib.Path(value['path']).name.startswith('option-')]
    # A read-only index has no execution-approval receipt. Keep optional records
    # searchable but never infer readiness from their pending row markers.
    active={key for key,value in milestones.items() if value['lifecycle']=='active'
            and not pathlib.Path(value['path']).name.startswith('option-')}
    claimed_options = [row for row in tasks if row['state']=='in_progress'
                       and any(value['milestone_id']==row['milestone_id'] for value in result['deferred_options'])]
    tasks=[row for row in tasks if row['milestone_id'] in active]
    projection_exists = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='index_milestone_projection'").fetchone()
    projection_order = {row['milestone_id']: (row['display_order'] if row['display_order'] is not None else 2147483647)
                       for row in records(connection, 'SELECT milestone_id,display_order FROM index_milestone_projection WHERE workspace_id=?', (workspace,))} if projection_exists else {}
    tasks.sort(key=lambda row: (projection_order.get(row['milestone_id'], 2147483647), row['path'], row['line']))
    for row in tasks:
        row['task_key']=row.get('explicit_id') or f"{row['path']}#{row['line']}"
        row['dependency_key']=(f"{row['milestone_id']}/{row['explicit_id']}"
                               if row.get('explicit_id') else row['task_key'])
        row['source']={'path':row['path'],'line':row['line'],'sha256':row['sha256']}
        row['prerequisites']=[]
        row['dependents']=[]
    by_explicit={}
    by_dependency_key={}
    for row in tasks:
        if row.get('explicit_id'):
            by_explicit.setdefault(row['explicit_id'], []).append(row)
        by_dependency_key.setdefault(row['dependency_key'], []).append(row)
    dependency_rows=records(connection,'SELECT * FROM index_task_dependencies WHERE workspace_id=?',(workspace,))
    dependencies={}
    for dep in dependency_rows:
        dependencies.setdefault(dep['source_key'],[]).append(dep)

    def dependency_candidates(dep, source_row):
        if dep.get('target_milestone_id'):
            return [item for item in by_explicit.get(dep['target_explicit_id'], [])
                    if item['milestone_id'] == dep['target_milestone_id']]
        candidates = [item for item in by_explicit.get(dep['target_key'], [])
                      if item['milestone_id'] == source_row['milestone_id']]
        return candidates or by_explicit.get(dep['target_key'], [])

    for source_row in tasks:
        for dep in (item for item in dependencies.get(source_row['dependency_key'], [])
                    if item.get('milestone_id') == source_row['milestone_id']):
            candidates = dependency_candidates(dep, source_row)
            reference = {'task_key': dep['target_key'], 'milestone_id': dep.get('target_milestone_id'),
                         'relationship': dep['relationship'], 'reason': dep.get('reason'),
                         'resolved': len(candidates) == 1}
            if len(candidates) == 1:
                target = candidates[0]
                reference.update({'task_key': target['task_key'], 'milestone_id': target['milestone_id'],
                                  'label': target['label'], 'state': target['state'], 'source': target['source'],
                                  'notes': target['notes'] if target['state']=='historical' else None})
                target['dependents'].append({'task_key': source_row['task_key'],
                                             'milestone_id': source_row['milestone_id'],
                                             'label': source_row['label'], 'state': source_row['state'],
                                             'source': source_row['source']})
            source_row['prerequisites'].append(reference)
    # Milestone-level dependencies are an explicit ordering constraint for all
    # tasks in the dependent milestone. Preserve the reason in the same
    # explained waiting bucket instead of treating display order as priority.
    milestone_dependencies=records(connection, "SELECT source, target, path, line FROM index_relationships WHERE workspace_id=? AND relation='depends_on' AND source LIKE 'milestone:%'", (workspace,))
    milestone_waiting={}
    milestone_review={}
    milestone_graph={}
    for relation in milestone_dependencies:
        source_id=relation['source'].removeprefix('milestone:')
        if source_id not in active:
            continue
        if relation['target'].startswith('external:'):
            target=relation['target']
            milestone_waiting.setdefault(source_id,[]).append(target)
            milestone_review.setdefault(source_id,[]).append(target)
            diagnostics.append(f"{relation['path']}:{relation['line']}: external milestone dependency requires manual reconciliation: {target}")
            continue
        target_id=relation['target'].removeprefix('milestone:')
        if target_id not in milestones:
            diagnostics.append(f"{relation['path']}:{relation['line']}: unresolved milestone dependency: {relation['target']}")
            continue
        target = milestones[target_id]
        if target_id in active:
            milestone_graph.setdefault(source_id,set()).add(target_id)
        target_rows=records(connection, "SELECT state FROM index_tasks WHERE workspace_id=? AND milestone_id=?", (workspace,target_id))
        unfinished=any(row['state'] in {'pending','in_progress','blocked'} for row in target_rows)
        unsafe_terminal=any(row['state'] in {'cancelled','historical'} for row in target_rows)
        accepted = (target['lifecycle'] == 'retired' and target.get('outcome') == 'completed'
                    and target.get('review') in {'passed', 'legacy', 'waived by owner'}
                    and bool(target_rows) and not unfinished)
        if not accepted:
            milestone_waiting.setdefault(source_id,[]).append(target_id)
            if (not target_rows or unsafe_terminal or target['lifecycle'] == 'retired'
                    or (not unfinished and target['lifecycle'] == 'active')):
                milestone_review.setdefault(source_id, []).append(target_id)
    milestone_cycles=[]
    milestone_colors={}
    for start in milestone_graph:
        if milestone_colors.get(start,0):
            continue
        milestone_colors[start]=1;trail=[start];positions={start:0}
        stack=[(start,iter(milestone_graph.get(start,())))]
        while stack:
            node,targets=stack[-1]
            try:
                target=next(targets)
            except StopIteration:
                stack.pop();milestone_colors[node]=2;positions.pop(node,None);trail.pop()
                continue
            color=milestone_colors.get(target,0)
            if color==0:
                milestone_colors[target]=1;positions[target]=len(trail);trail.append(target)
                stack.append((target,iter(milestone_graph.get(target,()))))
            elif color==1:
                milestone_cycles.append(trail[positions[target]:]+[target])
    if milestone_cycles:
        cycle_values=sorted({' -> '.join(cycle) for cycle in milestone_cycles})
        result['needs_review'].append({
            'reason':'milestone dependency cycle requires review',
            'cycles':cycle_values,
            'milestone_ids':sorted({item for cycle in milestone_cycles for item in cycle}),
        })
    for row in claimed_options:
        row['task_key']=row.get('explicit_id') or f"{row['path']}#{row['line']}"
        row['source']={'path':row['path'],'line':row['line'],'sha256':row['sha256']}
    in_progress=[row for row in tasks if row['state']=='in_progress'] + claimed_options
    if len(in_progress)>1:
        result['needs_review'].append({'reason':'multiple in-progress tasks own the ledger',
                                       'tasks':[row['task_key'] for row in in_progress],
                                       'milestone_ids': sorted({row['milestone_id'] for row in in_progress})})
    elif in_progress:
        result['resume'].append({'task':in_progress[0],'reason':'resume the sole in-progress task'})
    for row in tasks:
        if row['state']=='blocked':
            result['blocked'].append({'task':row,'reason':row['notes'] or 'status row is explicitly blocked'})
    for milestone_id in active:
        milestone_tasks=[row for row in tasks if row['milestone_id']==milestone_id]
        if milestone_tasks and all(row['state'] in {'completed','cancelled','historical'} for row in milestone_tasks):
            milestone = milestones[milestone_id]
            result['needs_review'].append({'milestone_id':milestone_id,
                'source': {'path': milestone['path'], 'line': milestone['line']},
                'reason':'all task rows are terminal; milestone acceptance and closure review are still required'})
    for row in tasks:
        if row['state']!='pending':
            continue
        reasons=[]
        if in_progress:
            reasons.append('another task is already in progress')
        if row['milestone_id'] in milestone_waiting:
            reason = 'milestone dependency is unfinished: '
            if row['milestone_id'] in milestone_review:
                reason = 'milestone dependency requires review: '
            reasons.append(reason + ', '.join(sorted(milestone_waiting[row['milestone_id']])))
        for dep in (item for item in dependencies.get(row['dependency_key'], []) if item.get('milestone_id') == row['milestone_id']):
            candidates = dependency_candidates(dep, row)
            if len(candidates) != 1:
                reasons.append(f"unresolved dependency: {dep['target_key']}")
                continue
            target=candidates[0]
            if target['state'] == 'historical':
                # Consumed failed attempts remain visible as evidence. Their
                # accepted successor, named in notes, owns any live gate.
                continue
            elif target['state'] == 'cancelled':
                reasons.append(f"dependency requires review: {dep['target_key']}")
            elif target['state']!='completed':
                reasons.append(f"dependency is {target['state']}: {dep['target_key']}")
        if reasons:
            result['waiting'].append({'task':row,'reason':'; '.join(reasons)})
        else:
            result['ready'].append({'task':row,'reason':'pending row has no unsatisfied explicit dependency'})
    # Detect cycles in the explicit task graph. A cycle is review work, even if
    # another independent task could technically be selected.
    graph={}
    for source, items in dependencies.items():
        source_rows=by_dependency_key.get(source, [])
        for source_row in source_rows:
            node=(source_row['milestone_id'], source_row['task_key'])
            for dep in items:
                if dep.get('milestone_id') != source_row['milestone_id']:
                    continue
                targets=dependency_candidates(dep,source_row)
                if len(targets) != 1:
                    continue
                for target in targets:
                    graph.setdefault(node, set()).add((target['milestone_id'], target['task_key']))
    # Iterative DFS keeps readiness safe for projects whose dependency depth is
    # greater than Python's recursion limit.
    colors={}; cycles=[]
    for start in graph:
        if colors.get(start, 0):
            continue
        colors[start]=1
        trail=[start]
        positions={start:0}
        stack=[(start, iter(graph.get(start, ())))]
        while stack:
            node, targets = stack[-1]
            try:
                target=next(targets)
            except StopIteration:
                stack.pop(); colors[node]=2; positions.pop(node, None); trail.pop()
                continue
            color=colors.get(target, 0)
            if color == 0:
                colors[target]=1; positions[target]=len(trail); trail.append(target)
                stack.append((target, iter(graph.get(target, ()))))
            elif color == 1:
                cycle=trail[positions[target]:] + [target]
                cycles.append(' -> '.join(f'{mid}/{key}' for mid,key in cycle))
    if cycles:
        cycle_values = sorted(set(cycles))
        cycle_milestones = sorted({node[0] for node in graph if any(f'{node[0]}/' in cycle for cycle in cycle_values)})
        result['needs_review'].append({'reason':'dependency cycle requires review', 'cycles': cycle_values,
                                       'milestone_ids': cycle_milestones})
    if diagnostics:
        result['needs_review'].append({'reason':'projection or source diagnostics require inspection', 'diagnostics':diagnostics})
    unresolved_history = sorted(key for key, value in milestones.items()
                                if value['lifecycle'] == 'retired' and value['review'] == 'unverified')
    if unresolved_history:
        reason = 'historical closure evidence requires review: ' + ', '.join(unresolved_history)
        result['needs_review'].append({'reason':reason, 'milestone_ids':unresolved_history})
        result['waiting'].extend({'task':entry['task'], 'reason':reason} for entry in result['ready'])
        result['ready'] = []
    return result


def readiness(connection, workspace, project_root=None, *, index_status=None):
    """Classify readiness, optionally reusing status read in the same snapshot."""
    with read_snapshot(connection):
        if index_status is None:
            index_status = status(connection, workspace, project_root=project_root)
        return _readiness(connection, workspace, project_root, index_status)


def workspace_id(connection, project_root, *, required=True):
    root=str(pathlib.Path(project_root).expanduser().resolve())
    row=connection.execute('SELECT workspace_id FROM workspaces WHERE project_root=?',(root,)).fetchone()
    if not row and required:raise AuditError('project has no indexed or audited workspace; use index sync')
    return row[0] if row else None


def _search(connection, workspace, query, *, kind=None, milestone_id=None, state=None, limit=50, offset=0, force_literal=False):
    pagination(limit,offset)
    info=status(connection,workspace)
    if not info.get('generation'):return {'index':info,'results':[]}
    clauses=['s.workspace_id=?'];values=[workspace]
    for column,value in [('kind',kind),('milestone_id',milestone_id),('state',state)]:
        if value is not None:clauses.append(f's.{column}=?');values.append(value)
    fts=info.get('search_mode')=='fts5' and not force_literal
    if query:
        clauses.append('index_fts MATCH ?' if fts else 'instr(lower(s.text),lower(?))>0');values.append(query)
    join=' JOIN index_fts ON index_fts.rowid=s.search_id' if fts and query else ''
    order='bm25(index_fts),s.path,s.line' if join else 's.path,s.line'
    rows=records(connection,"""SELECT s.search_id,s.workspace_id,s.path,s.line,
                                      s.kind,s.milestone_id,s.state,d.sha256,
                                      substr(s.text,1,240) AS snippet
                               FROM index_search s
                               JOIN index_documents d
                                 ON d.workspace_id=s.workspace_id AND d.path=s.path"""
                 +join+' WHERE '+' AND '.join(clauses)
                 +f' ORDER BY {order} LIMIT ? OFFSET ?',(*values,limit + 1,offset))
    more=len(rows)>limit;rows=rows[:limit]
    for row in rows:row['refreshed_at']=info['refreshed_at']
    return {'index':info,'query_mode':'fts5' if fts and query else 'literal',
            'limit':limit,'offset':offset,'more':more,'results':rows}


def search(connection, workspace, query, *, kind=None, milestone_id=None, state=None, limit=50, offset=0):
    with read_snapshot(connection):
        try:
            return _search(connection, workspace, query, kind=kind, milestone_id=milestone_id,
                           state=state, limit=limit, offset=offset)
        except sqlite3.OperationalError as exc:
            if not query or not any(phrase in str(exc).lower() for phrase in ('fts5: syntax error', 'unterminated string', 'no such column')):
                raise
            return _search(connection, workspace, query, kind=kind, milestone_id=milestone_id,
                           state=state, limit=limit, offset=offset, force_literal=True)


def _show(connection, workspace, path):
    info=status(connection,workspace)
    rows=records(connection,'SELECT * FROM index_documents WHERE workspace_id=? AND path=?',(workspace,path)) if info.get('generation') else []
    if not rows:raise AuditError('document is not in the published index')
    return {'index':info,'document':rows[0],**{table.removeprefix('index_'):records(connection,f'SELECT * FROM {table} WHERE workspace_id=? AND path=?',(workspace,path)) for table in DERIVED_TABLES[1:] if table != 'index_search'}}


def show(connection, workspace, path):
    with read_snapshot(connection):
        return _show(connection, workspace, path)
