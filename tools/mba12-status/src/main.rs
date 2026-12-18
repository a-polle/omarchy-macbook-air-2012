//! Readings for a MacBookAir5,1.
//!
//! `mba12-status --watch [secs]` keeps running and prints one JSON line per
//! interval with the mode, fan, cpu and mem readings, so the bar starts no
//! process between readings. `mba12-status mode|fan|cpu|mem|disk|batt` prints
//! one reading.

use std::fs;
use std::io::{self, Write};
use std::thread::sleep;
use std::time::Duration;

struct Reading {
    text: String,
    tooltip: String,
    class: &'static str,
}

impl Reading {
    fn new(text: String, tooltip: String, class: &'static str) -> Self {
        Reading {
            text,
            tooltip,
            class,
        }
    }

    fn json(&self) -> String {
        format!(
            "{{\"text\": {}, \"tooltip\": {}, \"class\": {}}}",
            quote(&self.text),
            quote(&self.tooltip),
            quote(self.class)
        )
    }
}

fn quote(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn read(path: &str) -> Option<String> {
    fs::read_to_string(path).ok().map(|s| s.trim().to_string())
}

fn read_int(path: &str) -> Option<i64> {
    read(path)?.parse().ok()
}

/// Python's round(): halves go to the even neighbour.
fn round_even(x: f64) -> i64 {
    let r = x.round();
    if (x - x.trunc()).abs() == 0.5 && (r as i64) % 2 != 0 {
        (r - x.signum()) as i64
    } else {
        r as i64
    }
}

fn dir_entries(dir: &str) -> Vec<String> {
    let mut v: Vec<String> = fs::read_dir(dir)
        .map(|it| {
            it.filter_map(|e| e.ok())
                .map(|e| e.path().to_string_lossy().into_owned())
                .collect()
        })
        .unwrap_or_default();
    v.sort();
    v
}

// The controller writes its effective profile after applying it.
fn mode() -> Reading {
    let profile = read("/run/air2012/profile")
        .or_else(|| read("/etc/mba-power.mode"))
        .unwrap_or_default();
    let (label, class) = match profile.as_str() {
        "saver" => ("Saver", "saver"),
        "balanced" => ("Balanced", "balanced"),
        "performance" => ("Performance", "performance"),
        _ => ("PWR ?", "unknown"),
    };
    let mut tip = format!("Power profile: {class}");
    for (index, name) in [(0, "Sustained"), (1, "Burst")] {
        if let Some(limit) = read_int(&format!(
            "/sys/class/powercap/intel-rapl:0/constraint_{index}_power_limit_uw"
        )) {
            tip.push_str(&format!("\n{name}: {:.1} W", limit as f64 / 1_000_000.0));
        }
    }
    Reading::new(label.into(), tip, class)
}

// --- fan and temperature ---------------------------------------------------

fn fan() -> Reading {
    let mut rpm: Option<i64> = None;
    let mut temp: Option<i64> = None;
    for dev in dir_entries("/sys/class/hwmon") {
        match read(&format!("{dev}/name")).as_deref() {
            Some("applesmc") => {
                if let Some(v) = read_int(&format!("{dev}/fan1_input")) {
                    rpm = Some(v);
                }
            }
            Some("coretemp") => {
                if let Some(v) = read_int(&format!("{dev}/temp1_input")) {
                    temp = Some(round_even(v as f64 / 1000.0));
                }
            }
            _ => {}
        }
    }
    let dash = |v: Option<i64>| v.map_or("--".to_string(), |v| v.to_string());
    let text = temp.map_or("--".to_string(), |t| format!("{t}°C"));
    let class = match temp {
        Some(t) if t >= 85 => "hot",
        Some(t) if t >= 75 => "warm",
        _ => "",
    };
    Reading::new(
        text,
        format!("CPU package {} °C\nFan {} rpm", dash(temp), dash(rpm)),
        class,
    )
}

// --- memory ----------------------------------------------------------------

fn mem() -> Reading {
    let (mut total, mut avail, mut swap_total, mut swap_free) = (0i64, 0i64, 0i64, 0i64);
    for line in read("/proc/meminfo").unwrap_or_default().lines() {
        let mut it = line.split_whitespace();
        let (Some(k), Some(v)) = (it.next(), it.next()) else {
            continue;
        };
        let v: i64 = v.parse().unwrap_or(0);
        match k {
            "MemTotal:" => total = v,
            "MemAvailable:" => avail = v,
            "SwapTotal:" => swap_total = v,
            "SwapFree:" => swap_free = v,
            _ => {}
        }
    }
    let gib = 1_048_576.0;
    let used = (total - avail) as f64 / gib;
    let swap = (swap_total - swap_free).max(0) as f64 / gib;
    let pct = if total > 0 {
        round_even(100.0 * (total - avail) as f64 / total as f64)
    } else {
        0
    };
    let tot = total as f64 / gib;
    let class = if pct >= 90 {
        "hot"
    } else if pct >= 75 {
        "warm"
    } else {
        ""
    };
    Reading::new(
        format!("{used:.1}/{tot:.1} GiB"),
        format!("RAM used {used:.1} of {tot:.1} GiB ({pct}%)\nswap used {swap:.1} GiB"),
        class,
    )
}

// --- cpu -------------------------------------------------------------------

/// (total, idle + iowait) jiffies from the first line of /proc/stat.
fn cpu_snap() -> (u64, u64) {
    use std::io::Read;
    let mut buf = [0u8; 512];
    let Ok(n) = fs::File::open("/proc/stat").and_then(|mut f| f.read(&mut buf)) else {
        return (0, 0);
    };
    cpu_counters(std::str::from_utf8(&buf[..n]).unwrap_or_default())
}

fn cpu_counters(stat: &str) -> (u64, u64) {
    let mut fields = stat
        .lines()
        .next()
        .unwrap_or_default()
        .split_ascii_whitespace();
    if fields.next() != Some("cpu") {
        return (0, 0);
    }
    // guest and guest_nice are already included in user and nice.
    let mut ticks = [0u64; 8];
    for (slot, raw) in ticks.iter_mut().zip(fields) {
        let Ok(value) = raw.parse::<u64>() else {
            return (0, 0);
        };
        *slot = value;
    }
    (ticks.iter().sum(), ticks[3] + ticks[4])
}

fn cpu(prev: (u64, u64), now: (u64, u64)) -> Reading {
    let (t0, i0) = prev;
    let (t1, i1) = now;
    let pct = if t0 > 0 && t1 > t0 {
        round_even(100.0 * (1.0 - i1.saturating_sub(i0).min(t1 - t0) as f64 / (t1 - t0) as f64))
    } else {
        0
    };
    let mut freqs: Vec<i64> = Vec::new();
    for c in dir_entries("/sys/devices/system/cpu") {
        let name = c.rsplit('/').next().unwrap_or("");
        let is_cpu = name.len() > 3
            && name.starts_with("cpu")
            && name[3..].bytes().all(|b| b.is_ascii_digit());
        if is_cpu {
            if let Some(f) = read_int(&format!("{c}/cpufreq/scaling_cur_freq")) {
                freqs.push(f);
            }
        }
    }
    let ghz = if freqs.is_empty() {
        0.0
    } else {
        freqs.iter().sum::<i64>() as f64 / freqs.len() as f64 / 1e6
    };
    let loadavg = read("/proc/loadavg").unwrap_or_else(|| "0 0 0".into());
    let load: Vec<&str> = loadavg.split_whitespace().take(3).collect();
    let class = if pct >= 90 {
        "hot"
    } else if pct >= 70 {
        "warm"
    } else {
        ""
    };
    Reading::new(
        format!("{pct}%"),
        format!(
            "CPU {ghz:.2} GHz average, {pct}% used\nload {} on {} threads",
            load.join(" "),
            freqs.len()
        ),
        class,
    )
}

// --- disk ------------------------------------------------------------------

fn disk() -> Reading {
    let mut st: libc::statvfs = unsafe { std::mem::zeroed() };
    let ok = unsafe { libc::statvfs(c"/".as_ptr(), &mut st) } == 0;
    if !ok {
        return Reading::new("--".into(), "Storage not readable".into(), "");
    }
    let frsize = st.f_frsize as f64;
    let total = st.f_blocks as f64 * frsize;
    let free = st.f_bavail as f64 * frsize;
    // shutil.disk_usage: used = (f_blocks - f_bfree) * f_frsize
    let used = (st.f_blocks - st.f_bfree) as f64 * frsize;
    let pct = round_even(100.0 * used / total);
    let gib = 1_073_741_824.0;
    let class = if pct >= 90 {
        "hot"
    } else if pct >= 80 {
        "warm"
    } else {
        ""
    };
    Reading::new(
        format!("{pct}%"),
        format!(
            "Storage used {} of {} GiB ({pct}%)\n{} GiB free on /",
            round_even(used / gib),
            round_even(total / gib),
            round_even(free / gib)
        ),
        class,
    )
}

// --- battery ---------------------------------------------------------------

fn batt() -> Reading {
    const B: &str = "/sys/class/power_supply/BAT0";
    let status = read(&format!("{B}/status")).unwrap_or_else(|| "Unknown".into());
    let Some(cap) = read_int(&format!("{B}/capacity")).filter(|c| *c >= 0) else {
        return Reading::new("--".into(), "No battery found".into(), "");
    };
    let cap = cap.min(100);
    let cur = read_int(&format!("{B}/current_now")).map(|c| c.abs());
    let now = read_int(&format!("{B}/charge_now"));
    let full = read_int(&format!("{B}/charge_full"));
    let mut eta = String::new();
    if let (Some(c), Some(now)) = (cur.filter(|c| *c > 0), now) {
        if status == "Discharging" {
            eta = format!("{:.1} h left", now as f64 / c as f64);
        } else if status == "Charging" {
            if let Some(full) = full {
                eta = format!("{:.1} h to full", (full - now) as f64 / c as f64);
            }
        }
    }
    let icon = if status == "Charging" {
        '\u{F0084}'
    } else if cap <= 15 {
        '\u{F0083}'
    } else {
        '\u{F0079}'
    };
    let mut tip = format!("Battery {cap}% ({})", status.to_lowercase());
    if !eta.is_empty() {
        tip.push_str(&format!(", {eta}"));
    }
    if let Some(lim) = read(&format!("{B}/charge_control_end_threshold")) {
        if !lim.is_empty() && lim != "100" {
            tip.push_str(&format!("\ncharge limit {lim}%"));
        }
    }
    let class = if cap <= 15 && status == "Discharging" {
        "hot"
    } else {
        ""
    };
    Reading::new(format!("{icon} {cap}%"), tip, class)
}

// --- main ------------------------------------------------------------------

fn watch(secs: u64) -> io::Result<()> {
    let out = io::stdout();
    let mut prev = cpu_snap();
    // A short first sample so the bar fills in at once.
    sleep(Duration::from_millis(250));
    loop {
        let now = cpu_snap();
        let line = format!(
            "{{\"mode\": {}, \"fan\": {}, \"cpu\": {}, \"mem\": {}}}\n",
            mode().json(),
            fan().json(),
            cpu(prev, now).json(),
            mem().json()
        );
        prev = now;
        let mut lock = out.lock();
        lock.write_all(line.as_bytes())?;
        lock.flush()?;
        drop(lock);
        sleep(Duration::from_secs(secs));
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let arg = args.first().map(String::as_str).unwrap_or("");
    let reading = match arg {
        "--watch" => {
            let secs = args
                .get(1)
                .and_then(|s| s.parse().ok())
                .filter(|s| *s > 0)
                .unwrap_or(5);
            // Exits quietly once the reader goes away (broken pipe).
            let _ = watch(secs);
            return;
        }
        "mode" => mode(),
        "fan" => fan(),
        "mem" => mem(),
        "cpu" => {
            let a = cpu_snap();
            sleep(Duration::from_millis(250));
            cpu(a, cpu_snap())
        }
        "disk" => disk(),
        "batt" => batt(),
        _ => Reading::new(
            "?".into(),
            "usage: mode|fan|mem|cpu|disk|batt, or --watch [secs]".into(),
            "",
        ),
    };
    println!("{}", reading.json());
}

#[cfg(test)]
mod counter_tests {
    use super::{cpu_counters, quote, round_even};

    #[test]
    fn escapes_control_characters() {
        assert_eq!(quote("a\\b\n\"c"), r#""a\\b\n\"c""#);
    }

    #[test]
    fn ties_round_to_even() {
        assert_eq!(round_even(32.5), 32);
        assert_eq!(round_even(33.5), 34);
    }

    #[test]
    fn counts_guest_time_once() {
        assert_eq!(
            cpu_counters("cpu 100 50 25 200 15 2 5 3 14 7\ncpu0 8 9"),
            (400, 215)
        );
        assert_eq!(cpu_counters("cpu 20 10 10 60"), (100, 60));
        assert_eq!(cpu_counters("cpu0 50 50 70 70"), (0, 0));
        assert_eq!(cpu_counters("cpu 1 x 9 8"), (0, 0));
    }
}
