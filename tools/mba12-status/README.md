# MacBook Air status reader

Use this optional Linux command to feed JSON to a custom status bar or monitor the 2012 Air from a terminal. The standard widget keeps its shell sampler. Installing the kit does not build or start this reader.

From this directory, with a current stable Rust toolchain, run

```sh
cargo test --locked
cargo build --release --locked
./target/release/mba12-status fan
./target/release/mba12-status --watch 5
```

A single query accepts `mode`, `fan`, `cpu`, `mem`, `disk` or `batt`. The response contains `text`, `tooltip` and `class` strings. Watch mode prints one JSON object per interval with the first four names as keys. The default interval is five seconds. Stop with Ctrl+C.

The reader samples Linux procfs, sysfs and the root filesystem. It reads the kit's active profile from `/run/air2012/profile`, with a fallback to the legacy `/etc/mba-power.mode`. Unknown profiles display as `PWR ?`. Battery estimates use the current charge rate on BAT0. No root access or changes to power settings are required.
