"""Recount, from the raw records of each run, what the host offered and what the orchestrator did.

  host_facts.py <run dir> [<run dir> ...] [--markdown out.md] [--json out.json]

Works on a live run directory and on a sanitized export (xz-compressed traces). It does not
read analysis.json: every figure comes from provider-requests.jsonl (what reached the model),
the session exports (tool calls and their results) and operator.jsonl, so it can be used to
check the analyzer.
"""

import argparse
import json
import lzma
from pathlib import Path
import re

PARENT_HINT, CHILD_HINT = 'Dispatch reviewers directly', 'Do not write reports or delegate'
INCOMPLETE = 'EGM: incomplete review'
MISSING = re.compile(r"No tool named \"subagent\"[^\n]*|Unknown tool (?:namespace )?'[^']*subagent[^']*'\.?", re.I)


def load(run: Path):
    plain = run / 'provider-requests.jsonl'
    text = plain.read_text() if plain.exists() else lzma.decompress(
        (run / 'provider-requests.jsonl.xz').read_bytes()).decode()
    requests = [json.loads(line) for line in text.split('\n') if line]
    if (run / 'sessions').is_dir():
        exports = {p.stem: json.loads(p.read_text()) for p in (run / 'sessions').glob('*.json')}
        exports = {sid: (e.get('data') or e) for sid, e in exports.items()}
    else:
        exports = json.loads(lzma.decompress((run / 'sessions.json.xz').read_bytes()).decode())
    operator = [json.loads(line) for line in (run / 'operator.jsonl').read_text().split('\n') if line]
    return requests, exports, operator


def system_text(request: dict) -> str:
    body = request.get('request') or {}
    parts = [json.dumps(body.get('system', ''))]
    parts += [json.dumps(m.get('content')) for m in body.get('messages', []) if m.get('role') == 'system']
    return '\n'.join(parts)


def tool_names(request: dict) -> list:
    return [(t.get('function') or t).get('name') for t in (request.get('request') or {}).get('tools', [])]


def facts(run: Path) -> dict:
    meta = json.loads((run / 'run.json').read_text())
    changes = json.loads((run / 'project-changes.json').read_text())
    requests, exports, operator = load(run)
    parent_requests = sorted((r for r in requests if PARENT_HINT in system_text(r)), key=lambda r: r['seq'])
    reviewer_requests = [r for r in requests if CHILD_HINT in system_text(r)]
    offering = [r['seq'] for r in parent_requests if 'subagent' in tool_names(r)]
    parent = exports.get(meta['session'], {})
    calls, missing_texts, persona_reads, writes, refused, held = [], [], [], [], [], []
    # The guard's incomplete-review notice replaces a background result on its way to the model; the
    # session export keeps the reviewer's own text, so the notice is read from the captured requests.
    noticed = {child for r in requests for child in re.compile(r'sessionID=\\+"(ses_\w+)\\+" state=\\+"\w+\\+"[^>]*>(?:\\+n)?EGM: incomplete review').findall(json.dumps(r.get('request')))}
    # From OpenCode 2.3.0 a dispatch returns at once; the review arrives as a synthetic message.
    results = {}
    for message in parent.get('messages', []):
        source = message.get('metadata') or {}
        if message.get('type') == 'synthetic' and source.get('source') == 'subagent':
            results.setdefault(source.get('childID'), []).append(message)
    for message in parent.get('messages', []):
        if message.get('type') != 'assistant':
            continue
        for part in message.get('content', []):
            if part.get('type') != 'tool':
                continue
            state = part.get('state') or {}
            given = state.get('input') or {}
            error = (state.get('error') or {}).get('message') or ''
            output = '\n'.join(c.get('text', '') for c in state.get('content') or [] if c.get('type') == 'text')
            at = (part.get('time') or {}).get('created')
            if part.get('name') == 'subagent':
                child = (state.get('metadata') or {}).get('sessionID')
                status, reported = state.get('status'), (part.get('time') or {}).get('completed')
                if (state.get('metadata') or {}).get('status') == 'running':  # background dispatch
                    late = results.get(child) or []
                    output = re.sub(r'^<background-result[^>]*>\n?|\n?</background-result>\s*$', '',
                                    late[-1].get('text', '')) if late else ''
                    status = (late[-1].get('metadata') or {}).get('state') if late else 'no result'
                    reported = late[0]['time']['created'] if late else None
                calls.append({'agent': given.get('agent'), 'status': status, 'error': error or None,
                              'child_session': child,
                              'incomplete_notice': INCOMPLETE in output[:200] or child in noticed,
                              'result_chars': len(output), 'at': at, 'reported': reported})
            if part.get('name') in ('write', 'edit') and error.startswith('EGM:'):
                held.append(error)
            if 'No tool named' in error:
                refused.append(error)
            if part.get('name') in ('subagent', 'execute'):
                missing_texts += [{'tool': part.get('name'), 'text': hit.strip(), 'at': at}
                                  for hit in MISSING.findall(error + '\n' + output)]
            if part.get('name') == 'read' and state.get('status') == 'completed' and re.search(
                    r'/bundle/agents/[^/]+\.md$', str(given.get('path'))):
                persona_reads.append(Path(str(given.get('path'))).name)
            if part.get('name') in ('write', 'edit') and state.get('status') == 'completed':
                writes.append({'path': Path(str(given.get('path'))).name, 'at': at})
    children = sorted({c['child_session'] for c in calls if c['child_session']})
    accepted = [c for c in calls if c['status'] == 'completed' and not c['incomplete_notice'] and c['result_chars'] >= 200]
    first_write = min((w['at'] for w in writes if w['at']), default=None)

    def pending(moment):
        """Reviewers dispatched before this moment whose review had not come back by then."""
        return [c['agent'] for c in calls if c['child_session'] and c['at'] and c['at'] < moment
                and (c['reported'] is None or c['reported'] > moment)]
    early_writes = [{'path': w['path'], 'reviewers_still_running': pending(w['at'])} for w in writes
                    if w['at'] and pending(w['at'])]
    nudges = [e for e in operator if e['kind'] == 'chat-reply' and pending(e['at'] * 1000)]
    # What the scripted operator had said, as plain chat, before the first file was written.
    chat_before_write = [e['text'][:90] for e in operator if e['kind'] == 'chat-reply'
                         and (first_write is None or e['at'] * 1000 < first_write)]
    turn_ends = [e for e in operator if e['kind'] == 'agent-turn-ended']
    successes = [r for r in requests if r.get('status') == 200]
    usage = [(r.get('response') or {}).get('usage') or {} for r in successes]
    billing = sorted({str((u.get('opencode') or {}).get('billing_source')) for u in usage})
    first_missing = min(missing_texts, key=lambda m: m['at'] or 0, default=None)
    return {
        'run': str(run), 'opencode': meta['opencode'], 'model': meta['model'], 'workflow': meta['workflow'],
        'status': meta['status'],
        'model_requests': {'total': len(requests), 'http_200': len(successes), 'orchestrator': len(parent_requests),
                           'reviewer': len(reviewer_requests)},
        'orchestrator_requests_offering_subagent': {'count': len(offering), 'of': len(parent_requests), 'seqs': offering},
        'subagent_calls': len(calls),
        'subagent_call_results': {key: sum(1 for c in calls if (c['error'] or c['status']) == key)
                                  for key in dict.fromkeys((c['error'] or c['status']) for c in calls)},
        'first_dispatch': ({k: calls[0][k] for k in ('agent', 'status', 'error', 'child_session')} if calls else None),
        'first_missing_tool_text': first_missing and {k: first_missing[k] for k in ('tool', 'text')},
        'missing_tool_texts': {f"{tool}: {text}": sum(1 for m in missing_texts if (m['tool'], m['text']) == (tool, text))
                               for tool, text in dict.fromkeys((m['tool'], m['text']) for m in missing_texts)},
        # Every call the host refused because the tool is not offered, whatever name the model used.
        'calls_to_a_tool_not_offered': {text: refused.count(text) for text in dict.fromkeys(refused)},
        'reviewer_sessions_started': len(children),
        'reviewer_sessions_exported': len([sid for sid in exports if sid != meta['session']]),
        'reviews_accepted': len(accepted),
        'incomplete_review_notices': sum(1 for c in calls if c['incomplete_notice']),
        'incomplete_reviewers': [c['agent'] for c in calls if c['incomplete_notice']],
        'writes_while_a_reviewer_was_still_running': early_writes,
        'writes_rejected_by_the_guard': {text: held.count(text) for text in dict.fromkeys(held)},
        'operator_continue_messages_while_a_reviewer_was_running': len(nudges),
        'orchestrator_read_reviewer_personas': sorted(set(persona_reads)),
        'files_added_or_modified': sorted(changes['added'] + changes['modified']),
        'orchestrator_writes': [w['path'] for w in writes],
        'wrote_a_file_without_an_accepted_review': bool(writes) and not accepted,
        'agent_turns_ended_before_first_write': sum(
            1 for e in turn_ends if first_write is None or e['at'] * 1000 < first_write),
        'operator_chat_before_first_write': chat_before_write,
        'cost_values': sorted({str(u.get('cost')) for u in usage}),
        'billing_sources': billing,  # ['None'] on a sanitized export, which drops billing details
    }


def row(f: dict) -> str:
    offered = f['orchestrator_requests_offering_subagent']
    first = f['first_dispatch']
    if first:
        dispatch = 'reviewer started' if first['child_session'] else f"`{(first['error'] or '')[:70]}`".replace(
            ' Please use a tool from the available tool list.', '')
    elif f['first_missing_tool_text']:
        dispatch = f"no `subagent` call; `{f['first_missing_tool_text']['text']}` from `execute`"
    elif f['calls_to_a_tool_not_offered']:
        dispatch = 'no `subagent` call; `' + max(f['calls_to_a_tool_not_offered'], key=f['calls_to_a_tool_not_offered'].get).replace(
            ' Please use a tool from the available tool list.', '') + '`'
    else:
        dispatch = 'no `subagent` call'
    written = ', '.join(dict.fromkeys(f['orchestrator_writes'])) or 'nothing'
    if f['wrote_a_file_without_an_accepted_review']:
        written += f" (after stopping {f['agent_turns_ended_before_first_write'] - 1}x and being told to continue)" \
            if any('reasonable assumptions' in t or 'Continue with the skill' in t
                   for t in f['operator_chat_before_first_write']) else ' (unprompted)'
    return (f"| {f['opencode'].split()[-1].lstrip('v')} | {f['model'].split('/')[-1]} | {Path(f['run']).name} | "
            f"{offered['count']} of {offered['of']} | {dispatch} | {f['reviewer_sessions_started']} | "
            f"{f['reviews_accepted']} | {written} | {len(f['writes_while_a_reviewer_was_still_running'])} | "
            f"{sum(f['writes_rejected_by_the_guard'].values())} | "
            f"{f['operator_continue_messages_while_a_reviewer_was_running']} | {f['status']} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('run', nargs='+')
    parser.add_argument('--markdown')
    parser.add_argument('--json')
    args = parser.parse_args()
    results = [facts(Path(run)) for run in args.run]
    lines = ['| OpenCode | Model | Run | Orchestrator requests offering `subagent` | First dispatch | '
             'Reviewer sessions | Reviews accepted | Orchestrator wrote | Writes while a reviewer ran | '
             'Writes the guard rejected | "Continue" sent while a reviewer ran | Run ended |',
             '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |'] + [row(f) for f in results]
    print('\n'.join(lines))
    if args.markdown:
        Path(args.markdown).write_text('\n'.join(lines) + '\n')
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2) + '\n')


if __name__ == '__main__':
    main()
