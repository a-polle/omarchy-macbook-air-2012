# Compatibility by model

| Model | Coverage | Current evidence |
| --- | --- | --- |
| MacBookAir5,1, i7-3667U, 8 GB | Reference target | [Real machine report](../reports/MacBookAir5-1.md), simulated installation and rollback |
| MacBookAir5,1, i5 or 4 GB | Matching hardware features only | No physical validation yet. i5 power and fan controls refused |
| MacBookAir5,2, 13-inch 2012 | Reports only | Related [wireless PR](https://github.com/omacom/omarchy/pull/10910), different chassis |
| Other Intel Air and Pro models | Reports only | No installation support |
| Apple silicon | Outside this project | Follow the official Omarchy instructions for your platform |

The preview checks DMI vendor, product name and Omarchy OS identity. The wireless option requires one network controller with PCI ID `14e4:4353`, the video option checks the i915 binding on `8086:0166`, and the internal light option checks `acpi_video0` with maximum raw 15. A replacement part may change eligibility.

Most normal devices are already handled by the OS. The USB FaceTime camera on this machine uses uvcvideo. It does not need the PCI camera firmware workflow used by some other Macs. The internal Apple trackpad uses bcm5974. Keep the stock i915 kernel driver for HD 4000. The i965 choice in this project is a user-space video acceleration driver.

See [the full settings inventory](changes.md) for what the owner changed and [the testing protocol](performance.md) for adding another machine.
