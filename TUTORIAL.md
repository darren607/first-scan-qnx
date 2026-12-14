# Trace the first scan through a QNX 8.0 startup script

Allow five minutes. Use the host and Python instructions in README.md. The goal is to find a broken manager launch order before attempting to build an image.

## 1. Read the device contract

Open kiosk.json. A scanner manager will provide /dev/scan0 and a receipt manager will provide /dev/receipt. Each has a separate client. A device present before startup can be listed under initial. In this example, only the console qualifies.

## 2. Find the first missed dependency

Run `python3 -B firstscan.py risky.build kiosk.json`. On line 3 the internal wait has no explicit limit. It can therefore spend 5,000 ms looking for the scanner path. The only declared provider starts on line 5. The script interpreter cannot start that provider during the earlier wait. The reader on line 4 has no correctly ordered wait.

The second wait also precedes its provider. The receipt manager is declared persistent and lacks a trailing ampersand. Even after the wait expires, that manager may prevent the next launch. Read the remaining findings before changing anything.

## 3. Repair the launch order

Copy risky.build to trial.build. Move both managers immediately below display_msg, ahead of either wait. Add a space and an ampersand to the end of each manager command. Leave each client after its own wait. Set the scanner allowance to 0.8 and the receipt allowance to 0.5 seconds. Compare with ordered.build.

Run `python3 -B firstscan.py trial.build kiosk.json --json`. Expect PASS, an empty issues list and 1,300 ms of wait caps against the 1,500 ms policy.

## 4. Verify the regression check

Change the scanner allowance to 1.1 and rerun. The result should be REVIEW with a BUDGET finding of 100 ms over. Revert the change. In a build pipeline, require exit 0 before passing the full buildfile to mkifs. A real target still needs instrumentation and timeout handling. Measure first successful reads as well as namespace availability before selecting real budgets.

## 5. Turn the script into a target check

Follow the README to export the probe, compile with QNX SDP 8.0 and run on an x86_64 QEMU guest. For a guest with /dev/null, replace the scanner path in both the build fragment and its policy with /dev/null. Regenerate and rebuild. The first path should report PRESENT even while the receipt device remains unavailable. This substitution only exercises the path lookup. Restore the original scanner path before testing real equipment.
