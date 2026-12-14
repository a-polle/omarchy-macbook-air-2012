# How to compare two installations

**The owner's impression.** Window motion, browsing and light coding feel very smooth on the configured i7 Air. A static wallpaper, disabled intros and paused video loops coexist with window animations and blur. This is a report of daily usability, with no claimed frame-rate improvement.

## Measurements so far

| Observation | Result | Interpretation |
| --- | --- | --- |
| Boot, one run | 26.847 s total | systemd's boot accounting includes firmware, loader, kernel and userspace. It does not measure browser readiness |
| Session with backup active at start | 20.53% CPU busy, 66°C median, 4,053 RPM median | 60 one-second observations, on AC, Performance selected |
| Same minute | 3,532 MiB median available, about 12 MiB swap used | Linux available memory includes reclaimable cache |
| Same minute | Zero package throttle events reported since boot | A counter reading for this period, with no longevity prediction |
| Wireless, 12 × 25 s | Link up at every window boundary. Carrier changes and RX/TX error deltas all zero | No generated traffic. Gaps excluded |
| Video | i965 advertises H.264 decoding | Individual browsers and codecs still need checking |
| Battery | Replacement pack, five cycles, controller can report over 100% | No validated runtime measurement |

The [machine report](../reports/MacBookAir5-1.md) has the full context. A separate [longer sample](../reports/five-minute-sample.json) includes passive wireless counters. Link state and driver counters cannot measure captive portal reliability, throughput or packet loss over the internet.

### Earlier thermal notes

The owner's prior log for this particular Air describes a 150-second all-core run at the 13/15 W setting, about 2.5 GHz, 82–84°C and around 4,000 RPM, with no throttling reported. Earlier higher sustained limits produced substantially more heat. The raw benchmark data and identical stock baseline are unavailable. Treat those observations as history, never as a target for another machine. No stress test was run to create this repository.

## Report your own results

Start within your normal Hyprland session. A sandbox or SSH-only session can hide the graphics, service, network or audio interfaces. Use one folder per configuration. These files stay local.

```bash
mkdir -p local-reports/stock
./setup.sh --report > local-reports/stock/report.md
./setup.sh --report --json > local-reports/stock/report.json
./setup.sh --benchmark --seconds 300 > local-reports/stock/session.json
```

The report commands take separate snapshots. For storage counters, `./setup.sh --report --storage` additionally tries non-interactive sudo for SMART on the Apple SATA SSD and Btrfs root counters. It does not spin up a sleeping drive to start a test. Missing privileges or unsupported hardware leave those fields unavailable. Review the output locally before sharing.

To reproduce the shape of the longer sample, run `./setup.sh --benchmark --seconds 25 --windows 12`. Each window has its own starting and ending counters. The reference windows were collected sequentially in separate commands. Gaps between windows are excluded.

The sampler observes an existing workload for 1–3,600 seconds, sleeping one second between samples. No synthetic load or network requests are generated. CPU busy time uses changes in the first eight aggregate `/proc/stat` counters, excluding idle and I/O wait. Frequency is the mean of available CPU policy samples. Wireless changes come from the single PCI wireless interface. A reset counter, absent driver statistic or multiple interfaces can leave readings unavailable.

### A small, reproducible comparison

1. Record machine identifier, CPU, installed RAM, battery age, charger state, brightness level, ambient temperature if known, kernel, desktop effects, wallpaper type and selected profile. Never include SSIDs, serial numbers or location.
2. Start with a stock session. Let updates and indexing finish. Record the number of background apps. Wait five minutes after login, then sample five minutes untouched.
3. Time three boots using `systemd-analyze time` and separately measure from login to a responsive terminal with a stopwatch. Report the median and range. Record three launches of the same browser with an empty local page. Keep cold and warm launches separate.
4. Reuse the same local document, editor and browser tabs for a five-minute work sample. For video, use the same locally stored H.264 clip at the same resolution for five minutes. Record dropped frames from your player and whether it actually used hardware decoding. Avoid comparing two websites that serve different codecs.
5. Test ordinary multitasking over a longer session and report fan response or throttling. Skip sustained load on a machine with temperature or cooling problems. For battery data, repeat the same activity unplugged at a fixed brightness. The sampler reports approximate discharge watts only if readings were available and discharging throughout. For runtime use a measured start, end and elapsed time.
6. Change one option, restart as needed and repeat in `local-reports/changed/` with the same conditions. Report regressions too. A different laptop, battery or network is a separate case, not a controlled baseline.

### Community questions

- **Public Wi-Fi** — Did the network connect, did the sign-in page appear and did the link survive sleep? Share the adapter, driver, band and outcome only.
- **Games** — Untested here. Share the title, graphics settings, resolution, launch method, approximate frame rate, session duration and fan behavior. A negative result helps too.
- **Base-spec models** — Particularly welcome are i5 and 4 GB results, including what worked before installing any components.

## Privacy

The report uses a fixed list of fields. It discards the free-form details in Omarchy's rollcall output. It never uploads anything. Do not publish whole system dumps, raw journals, connectivity profiles, home directories, local undo journals or a screenshot of a personal desktop. Review the individual Markdown or JSON files you intend to share.
