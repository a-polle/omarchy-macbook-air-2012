# Additional BCM43224 hardware report from the 11-inch Air

I can add a result from the **MacBookAir5,1** (11-inch Mid-2012) to the 5,2 testing in this PR. This was a manual package installation, with subsequent boot verification. I haven't run the PR installer or its migration.

| Item | Observation |
| --- | --- |
| OS and kernel | Omarchy 4.6.1-1 stable, `7.3.6-17-omarchy` |
| Adapter | BCM43224, `14e4:4353` rev 01 |
| Driver | `broadcom-wl-dkms 6.30.223.271-50` with matching Omarchy kernel headers |
| Build and binding | DKMS reported installed for this kernel. PCI and NetworkManager both reported `wl` |
| NetworkManager | 1.58.1, connected on 2.4 GHz at inspection |
| Rollcall | Wi-Fi passed, 10/10 overall |

I had initial wireless trouble during setup. Public Wi-Fi has been easy to use on the configured system. I saw a kernel warning from `wl` at boot and a signal-monitoring warning from wpa_supplicant. The connection was up when checked. I have no paired throughput measurements to resolve the upload performance question.

I also sampled the Linux interface counters in twelve separate 25-second windows, totaling five minutes of ordinary use. The link was up at both ends of every window. Carrier changes and reported RX/TX errors increased by zero within those windows. The sampler generated no test traffic. These counters do not measure end-to-end packet loss or cover the gaps between windows.

One important limitation is that my machine has redundant local blacklist files in addition to the package's own rules. The package on this system already covers the modules in those files. A clean installation with only the package rules would be a useful independent test.

I'd be interested in a first-install test on another 5,1, especially how it behaves after sleep and a kernel upgrade. This observation supports offering the driver on this hardware. It doesn't establish that all existing working installations with that PCI ID should be migrated.
