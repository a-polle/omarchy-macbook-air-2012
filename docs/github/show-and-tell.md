# My 2012 11-inch MacBook Air became my daily travel laptop with Omarchy

I keep putting a 14-year-old laptop in my travel bag, and I wanted to share what made that possible.

What surprised me most was how smooth Omarchy feels on this little Air. I still use window animations, blur and a glassy bar. I chose a still wallpaper, disabled the background intros and paused the live wallpaper engine. I could keep the parts of the desktop I enjoy without spending CPU time animating the background.

Day to day, I've found Omarchy much easier to use on this machine than the other operating systems I tried. Public Wi-Fi is my favorite example. On one previous OS I spent hours trying to get connected and never got it working. On my configured Omarchy setup I've had zero trouble joining public Wi-Fi. That's my experience on the networks I've used. I didn't run a controlled comparison between drivers or operating systems.

The Air felt almost right out of the box. I did have to sort out the Broadcom wireless driver, and I later tuned power and cooling, fixed the brightness keys and adjusted the background. Interestingly, I've encountered much more heat and lag on my 15-inch 2015 MacBook Pro running Omarchy. I'd love to hear whether other Intel Mac owners have seen something similar.

## A fair comparison

This is the **11.6-inch Mid-2012 MacBook Air, MacBookAir5,1**, with the **2.0 GHz Core i7-3667U and 8 GB RAM**. Those were the highest CPU and memory options [Apple offered for this model](https://support.apple.com/en-in/112008). It also has a **new replacement battery**. The graphics are still Intel HD 4000 and the screen is 1366 × 768. I wouldn't assume the base i5 with 4 GB or an original battery will give exactly the same experience.

On Omarchy 4.6.1, kernel `7.3.6-17-omarchy`, all **10 checks in `omarchy rollcall` passed** on the configured machine. Mesa identified the Intel GPU, and VA-API reported H.264 decoding through i965. During a one-minute working session with a backup active at the start, the CPU package ranged from 62 to 69°C. The package throttle counter stayed at zero. That's a snapshot, and the longer-term battery life is still an open question.

## What I'd like to give back

I've put together a [community setup kit and hardware report](https://github.com/a-polle/omarchy-macbook-air-2012) for other owners. It uses the official Omarchy installer. After installation you can preview the safe everyday set (`wallpaper`, `brightness`, `graphics`, `widget`) with `./setup.sh --dry-run --recommended` and apply it with `./setup.sh --recommended`, or pick individual changes and run the diagnostics alone.

The installer has been exercised on simulated systems. The hardware report comes from my already configured Air. I kept this daily driver intact, so I'd especially appreciate a fresh-install report from someone with a spare machine or drive. The power and fan options are experimental.

There is already good work underway on [BCM43224 support](https://github.com/omacom/omarchy/pull/10910) and [brightness recovery](https://github.com/omacom/omarchy/issues/12762). I'd be happy if the useful bits eventually made their way into Omarchy and people needed fewer workarounds.

## How does yours run?

I'd love results from i5 or 4 GB owners, including whether Wi-Fi worked on the first boot, whether the screen comes back from minimum brightness and how well the machine resumes after closing the lid. I haven't tested gaming yet. If you have, please share the game, resolution, settings and how it felt after playing for a while.

I wouldn't recommend this machine for heavy video editing or running local AI models. For what I actually do on the road, it's been a joy. Thank you to everyone building Omarchy.

**This started with a cute little laptop whose design I fell in love with. It's become my reliable daily driver for travel, mainly for browsing, light coding and everyday work.**
