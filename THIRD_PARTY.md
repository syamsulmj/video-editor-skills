# Third-party assets

| Asset | Source and license |
| --- | --- |
| Nunito Sans roman and italic | Google Fonts. [SIL Open Font License 1.1](docs/third-party/OFL-NunitoSans.txt) |
| Instrument Serif Italic | Google Fonts. [SIL Open Font License 1.1](docs/third-party/OFL-InstrumentSerif.txt) |
| Noto Color Emoji | Google Noto Emoji. [SIL Open Font License 1.1](docs/third-party/OFL-NotoColorEmoji.txt) |
| Inter | Bundled by claude-shorts. [SIL Open Font License 1.1](skills/video-editor/assets/fonts/OFL-Inter.txt) |
| `face_detection_yunet_2023mar.onnx` | OpenCV Zoo, copyright Shiqi Yu. [MIT License](docs/third-party/MIT-YuNet.txt) |

- The room-tour preset and original editing workflow come from khai-editor, used with the author's permission. [khai-editor](https://github.com/enquirykhai-blip/khai-editor)
- The transcription and production scripts include work from claude-shorts by Ansub Khan, licensed under MIT. [claude-shorts](https://github.com/Ansub/claude-shorts) · [MIT license](docs/third-party/claude-shorts-LICENSE)

## Downloaded at setup, not included

- Playwright and Chromium (Apache-2.0 and the Chromium licences) are installed into the user's cache by `ve motion setup` when the user adds the browser renderer.
- Chatterbox Multilingual by Resemble AI (MIT) is only used if the user installs it for the optional AI tone guide. Its output keeps the inaudible watermark.
