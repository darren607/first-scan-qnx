# First Scan

Check startup order and path waits in a QNX 8.0 mkifs buildfile before constructing an image. A persistent device manager running in the foreground can prevent every later command from launching. A misplaced wait can consume its full allowance before the manager that creates the path even starts.

## Run the host tool

Use macOS or Linux with Python 3.9+ and its standard library. No build step, network, third-party modules, target hardware or emulator is required. The analysis target is a QNX SDP 8.0 mkifs startup fragment. The software runs on the host. The included synthetic fragments illustrate the same script syntax for a hardware or QEMU target. They omit the bootstrap, drivers, executables and file list needed to build a bootable image.

From this directory run

```sh
python3 -B -m unittest -v
python3 -B firstscan.py risky.build kiosk.json
python3 -B firstscan.py ordered.build kiosk.json --json
```

The first analysis deliberately exits 1. The second exits 0. Exit 2 indicates malformed or explicitly unsupported input. Compare per-line events and findings with the [hands-on tutorial](TUTORIAL.md).

## Model

The policy maps executable base names to one resource path each. Declare persistent background managers under `producers`, clients under `consumers`, devices ready before the section under `initial`, and the total permitted sum of internal wait ceilings under `budget_ms`. Each managed path has one provider. Names and paths must match exactly.

In `firstscan.py`, `parse()` reads one inline `[+script] name = {` block with a closing brace on its own line. It recognizes whitespace-separated background markers and single groups of command modifiers. `check()` follows launches and path barriers in order. A second manager start invalidates the prior wait for its path. An internal `reopen` defaults to /dev/console. Both `waitfor` and `reopen` default to five seconds and take tenths. The external wait utility has a different interface and is rejected here.

## Boundaries

Use a normalized, expanded script with one command per line. Includes, macros, aliases, shell syntax, generated commands, multiple script sections and persistent attributes are outside the model. Isolate the supported block before use. Unknown commands trigger manual review. A pass means the supplied sequence satisfies the declared checks only. A path can time out or exist before the device is operational. Always verify the real image on its target. The sum of configured wait allowances excludes command execution, scheduler delays and all other work. It cannot predict boot duration.

## Reference

* [QNX SDP 8.0 mkifs, Script files](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html)
* [OS image buildfiles](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile.html)
* [External waitfor utility](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/w/waitfor.html)

Developed with AI coding assistance. The synthetic kiosk contains no shop records or proprietary scanner integration. MIT licence.

## Generate and build a QNX 8.0 target probe

The optional export converts each accepted internal wait or reopen into a C namespace check with the original buildfile line number. It refuses to generate a probe for a failed script. Use a licensed QNX SDP 8.0 development shell with qcc and an existing x86_64 QNX 8.0 QEMU guest. No special scanner hardware is needed to exercise the missing-device result.

```sh
python3 -B firstscan.py ordered.build kiosk.json --emit-probe > probe.c
qcc -Vgcc_ntox86_64 -o probe probe.c
```

Copy the binary into an executable directory in the guest using your usual development transfer method. Run `./probe` from that directory. Without the synthetic managers, expect UNAVAILABLE for lines 5 and 7 and exit 1. With both paths available, expect PRESENT and exit 0. For a positive smoke test follow the tutorial. The generated code calls stat, measures its duration with ClockCycles and reads the cycle rate from SYSPAGE_ENTRY(qtime). The reported microseconds are approximate and reflect a single lookup, separate from the configured startup wait limits.

The host analyzer and a host-only C smoke build were tested on macOS. Target cross-compilation and guest execution remain unverified. HOST_CHECK explicitly omits QNX timing for a standard C host smoke test. Leave it off when using qcc.

* [QNX SDP 8.0 qcc variants](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/q/qcc.html)
* [QNX 8.0 ClockCycles timing and frequency caveats](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/clockcycles.html)
