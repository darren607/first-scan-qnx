#!/usr/bin/env python3
"""First Scan | Host checks for an inline QNX 8.0 mkifs [+script] section."""
import argparse
import json
from pathlib import Path
import re
import shlex
import sys

def parse(text):
    """Yield line, attributes, command, arguments and background flag."""
    active = seen = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if not active:
            if '+script' in line:
                if seen or not re.fullmatch(r'\[\+script\]\s+[^=\s]+\s*=\s*\{', line):
                    raise ValueError(f'L{n}: expected one inline [+script] name = {{ block')
                active = seen = True
            continue
        if line == '}':
            active = False
            continue
        attrs = set()
        if line.startswith('['):
            head, end, line = line.partition(']')
            attrs = set(head[1:].split())
            if not end or not line.strip():
                raise ValueError(f'L{n}: malformed or persistent modifier')
        words = shlex.split(line, comments=True)
        bg = bool(words) and words[-1] == '&'
        if bg:
            words.pop()
        if not words or '&' in words or words[0].startswith('[') or words[-1].endswith('&'):
            raise ValueError(f'L{n}: unsupported command, separate & with whitespace')
        yield n, attrs, words[0], words[1:], bg
    if active or not seen:
        raise ValueError('missing or incomplete inline [+script] block')

def check(text, policy):
    if not isinstance(policy, dict):
        raise ValueError('expected a JSON object')
    producers, consumers = policy.get('producers'), policy.get('consumers')
    initial, budget = policy.get('initial', []), policy.get('budget_ms')
    if not isinstance(initial, list) or type(budget) != int or budget < 0:
        raise ValueError('invalid initial paths or nonnegative budget_ms')
    if not all(isinstance(d, dict) for d in [producers, consumers]):
        raise ValueError('provide producers and consumers as command-to-path objects')
    if not all(isinstance(s, str) and s.startswith('/') for s in
               initial + list(producers.values()) + list(consumers.values())):
        raise ValueError('use absolute resource paths')
    if len(set(producers.values())) != len(producers):
        raise ValueError('expected one producer per path')
    starts, barriers = set(initial), set(initial)
    events, issues, cap = [], [], 0
    for n, attrs, cmd, args, bg in parse(text):
        def issue(kind, info):
            issues.append(dict(line=n, code=kind, detail=info))
        def event(info):
            events.append(dict(line=n, detail=info))
        if cmd in ('waitfor','reopen'):
            if '+external' in attrs or bg:
                raise ValueError(f'L{n}: only foreground internal waits supported')
            if cmd == 'reopen' and not args:
                args = ['/dev/console']
            if not 1 <= len(args) <= 2 or not args[0].startswith('/'):
                raise ValueError(f'L{n}: use {cmd} /path [seconds] for internal waits')
            path = args[0]
            token = args[1] if len(args) == 2 else '5.0'
            if not re.fullmatch(r'\d+(\.\d)?', token):
                raise ValueError(f'L{n}: specify whole seconds or tenths')
            whole, _, tenth = token.partition('.')
            ms = int(whole)*1000 + int(tenth or 0)*100
            cap += ms
            event(f'{cmd:12} {path:20} {ms:5} ms cap')
            if path not in starts:
                issue('ORDER', f'{path} has no earlier producer or initial entry')
            elif not ms:
                issue('ZERO', f'{path} has no positive wait allowance')
            else:
                barriers.add(path)
        else:
            name = Path(cmd).name
            need = consumers.get(name)
            if need and need not in barriers:
                issue('RACE', f'{name} needs a prior valid wait for {need}')
            if name in producers:
                path = producers[name]
                if not bg:
                    issue('BLOCK', f'{name} is a persistent manager, start it with &')
                else:
                    starts.add(path)
                    if path not in initial:
                        barriers.discard(path)
            if need or name in producers:
                event(f'{"launch" if bg else "foreground":12} {name}')
            elif name != 'display_msg':
                issue('REVIEW', f'undeclared command {name}, verify its effect manually')
    if cap > budget:
        issues.append(dict(line=None, code='BUDGET', detail=f'{cap-budget} ms over budget'))
    return dict(result='REVIEW' if issues else 'PASS', wait_cap_ms=cap,
                budget_ms=budget, events=events, issues=issues)

def target_probe(text, policy):
    """Emit C for a QNX 8.0 client-side preflight. Use a trusted policy."""
    if check(text, policy)['issues']:
        raise ValueError('resolve findings before exporting the target probe')
    calls = []
    for n, _, cmd, args, _ in parse(text):
        if cmd not in ('waitfor', 'reopen'):
            continue
        path = args[0] if args else '/dev/console'
        if not re.fullmatch(r'/[A-Za-z0-9_./-]+', path) or '..' in path.split('/'):
            raise ValueError('use simple absolute paths for probe generation')
        calls.append(f'    if (observe("{path}", {n})) failed = 1;')
    if not calls:
        raise ValueError('no internal path waits to probe')
    return r"""/* First Scan | generated path snapshot for QNX SDP 8.0 */
#include <stdio.h>
#include <stdint.h>
#include <sys/stat.h>
#if defined(__QNXNTO__)
#include <sys/neutrino.h>
#include <sys/syspage.h>
#elif !defined(HOST_CHECK)
#error Build with QNX qcc or explicitly select HOST_CHECK for a host smoke test
#endif

static int observe(const char *path, unsigned line) {
    struct stat buf;
#ifdef __QNXNTO__
    uint64_t before = ClockCycles();
#endif
    int missing = stat(path, &buf) != 0;
#ifdef __QNXNTO__
    uint64_t elapsed = ClockCycles() - before;
    uint64_t hz = SYSPAGE_ENTRY(qtime)->cycles_per_sec;
#endif
    printf("L%u %s %s", line, path, missing ? "UNAVAILABLE" : "PRESENT");
#ifdef __QNXNTO__
    if (hz) printf(" stat_us_approx=%.3f", 1000000.0 * (double)elapsed / (double)hz);
#endif
    putchar(10);
    return missing;
}

int main(void) {
    int failed = 0;
""" + "\n".join(calls) + """
    return failed;
}
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('build', type=Path)
    ap.add_argument('policy', type=Path)
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument('--json', action='store_true')
    modes.add_argument('--emit-probe', action='store_true',
                       help='write QNX 8.0 C probe to stdout for a passing script')
    args = ap.parse_args()
    try:
        text = args.build.read_text(encoding='utf8')
        policy = json.loads(args.policy.read_text(encoding='utf8'))
        if args.emit_probe:
            print(target_probe(text, policy), end='')
            return 0
        r = check(text,policy)
    except (OSError, ValueError) as err:
        print(f'Input error: {err}', file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(f'First Scan   /   {args.build.name}   /   mkifs [+script]')
        for e in r['events']:
            print(f"  L{e['line']:02d}   {e['detail']}")
        print(f"\n{r['result']}   |   Wait caps {r['wait_cap_ms']} ms   |   Budget {r['budget_ms']} ms")
        for i in r['issues']:
            loc = 'L%02d'%i['line'] if i['line'] else '   '
            print(f"  {loc}   {i['code']:7} {i['detail']}")
    return int(bool(r['issues']))

if __name__ == '__main__':
    sys.exit(main())
