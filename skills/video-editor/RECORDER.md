# Hosting the recorder

`ve prompter script.json --record --work WORK` serves the page and saves the takes itself. To host the same page on another HTTPS server, save it (`curl http://127.0.0.1:8765/ > recorder.html` while the command runs) and publish that file. Its buttons are English; add `--ui ms` to the command for Malay ones. The script's own language does not change them.

By default the page uses addresses next to itself: `lines`, `take` and `done`. Two query parameters change them:

```
recorder.html?lines=<url of the lines>&upload=<base url for take and done>
```

The other server provides:

| Request | What it does |
| --- | --- |
| `GET lines` | Returns `{"lines": ["…", "…"]}`, the script in reading order. |
| `POST take?line=N&take=K` | The body is the video (`video/mp4`, `video/quicktime` or `video/webm`). Line 1 is the hook; line 0 is a take of the whole script. Reply `{"ok": true, "take": K}` once it is saved: the page then deletes its own copy. Never overwrite a take that exists; save it under the next number and return that. |
| `POST done` | `application/json`. Reply `{"ok": true, "takes": <count>}`. |

The page sends the recordings to whatever `upload` says, so only open links to it that you made yourself. A server on a different origin from the page also has to allow it with CORS.

To use the takes, copy them into `WORK/takes` as `line-NN-take-KK.mp4` (or `.mov`, `.webm`) and run `ve takes join`.
