# Third-party notices

vulcan-lcd is released under the MIT License (see `LICENSE`). It contains no
third-party code, and its only dependency is pyserial.

It was, however, written with reference to the public reverse-engineering work
listed below. Protocol facts (byte layouts, command numbers, timings) are not
copyrightable expression, and no source code or article text was copied. The
projects deserve the credit all the same, and the license texts of the two
MIT-licensed code bases are reproduced at the end of this file so that the
attribution travels with the project.

## Sources

| Source | What this project took from it | License |
|---|---|---|
| [ChangLe2002/vulcan-lcd-uploader](https://github.com/ChangLe2002/vulcan-lcd-uploader) (`docs/PROTOCOL.md` and its source) | First-generation screen (LCD2, `0C45:9830`): frame layout, legacy announce, list push, slot rule, the "4KB slices with a 2ms gap" write rule | MIT, Copyright (c) 2026 常乐 (Changle) |
| whgjjim, 《iGame七彩虹Vulcan火神小屏幕通信协议》 (CSDN, 2025-06) | The original public account of the first-generation protocol, as cited by the project above. Only factual parameters were used; no text was reproduced. | CC BY-SA 4.0 |
| [zhehaosun717/igame-vulcan-lcd-tool](https://github.com/zhehaosun717/igame-vulcan-lcd-tool) | USB VID:PID of the first-generation screen; notes on serial-port behaviour | MIT, Copyright (c) 2026 zhehaosun717 |
| [wiselike/LCD](https://github.com/wiselike/LCD) | Cross-reference on device behaviour | Apache-2.0 |

The second-generation protocol (LCD5A) was worked out in this project, by
analysing the vendor software for interoperability and by testing on real
hardware.

## Dependency

| Component | License | Project |
|---|---|---|
| pyserial | BSD-3-Clause | https://github.com/pyserial/pyserial |

pyserial is installed from PyPI as a normal dependency and is not
redistributed in this repository.

## MIT License texts

### ChangLe2002/vulcan-lcd-uploader

```
MIT License

Copyright (c) 2026 常乐 (Changle)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### zhehaosun717/igame-vulcan-lcd-tool

Copyright (c) 2026 zhehaosun717. The remaining text is identical to the MIT
License printed above.
