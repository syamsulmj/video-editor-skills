# Record your voiceover

A real voice sounds better than a computer voice, especially when you mix languages. You only need your phone.

## Before you record

1. Ask your agent for the script: it runs `ve voiceover script` and gives you numbered lines with a note on how to say each one.
2. Read the script out loud once. Change any line that feels awkward. Short lines are better.
3. Add your brand and product names to the `glossary` in your brand file, spelled the way they should appear on screen. The captions use that spelling, not what the speech engine hears.

## Record on an iPhone

1. Open **Voice Memos**.
2. Go to **Settings → Audio Quality** and choose **Lossless**.
3. Tap the red button and read the lines in order. Say every line **twice**. A spare take is the easiest way to get a clean one.
4. Leave a short breath between lines. Do not cut anything yourself.
5. Tap **Done**. Open the recording, tap **⋯**, choose **Share**, and send the file to your computer (AirDrop, email or a cloud folder).

On Android, use the Recorder app or any voice recorder at its best quality setting.

## Room, distance and voice

- A small room with soft things (a bed, a sofa, curtains) sounds best. A bathroom or an empty kitchen echoes.
- Switch off fans, air-conditioning and notifications. Put the phone on Do Not Disturb.
- Hold the phone about a hand-width from your mouth, a little to the side, so your breath does not pop on it.
- Do not move while you read. Keep the same distance for every line.
- Smile on the friendly lines and read the tired lines tired. The tone notes in the script say which is which.

## Send it to your agent

Give your agent the file's path, for example "here is my recording: ~/Downloads/voice.m4a". It runs:

```
ve voiceover import voice.m4a --plan PLAN --work WORK
```

It finds each line, picks the cleaner take, removes the dead air (it keeps short breaths), never cuts inside a word, cleans the sound, and fits the scenes to your voice. It tells you if a line was not found. Record that line again and send a new file.

To choose a different take for a line, say so: for example "use take 2 for line 3".

## Want to hear it first?

On a laptop with plenty of memory, the optional AI guide can read the script so you can hear the pace. It is only a guide. It is off by default and it is not for the final video. Never copy someone's voice unless they agreed.
