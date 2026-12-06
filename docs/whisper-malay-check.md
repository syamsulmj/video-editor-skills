# Compare Whisper models on Malay speech

1. Choose a 30–60 second clip with the speech and background noise you usually record.
2. Write exactly what is said in `ref.txt`. Include fillers and repeated words.
3. On a computer with the models installed, transcribe the clip into separate work folders with language `ms`. Compare `small`, `large-v3-turbo-q5_0` and `large-v3` using the same clip.
4. Run `ve wer ref.txt <work>/transcript.json` on each result. Lower is better. Listen for missed names and numbers as well.
5. If small trails large-v3 by more than eight percentage points, check whether turbo closes the gap enough for the additional disk space. Record both the Malay and English results before choosing the profile default.

The current default is provisional. Model sizes are listed by the [whisper.cpp model publisher](https://huggingface.co/ggerganov/whisper.cpp/tree/main).
