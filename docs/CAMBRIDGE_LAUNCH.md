# Starting the class

**Once, before the day**
1. Put the game in a short folder such as `C:\thv\game`. From a zip: download `https://github.com/eugendimant/the-human-variable/archive/<hash>.zip`, extract it to `C:\thv_tmp` and move the one folder inside it to its place. Copy an existing `.cloudflared` folder across, so cloudflared (about 55 MB) is not downloaded again.
2. Put the slides (`..._live.html`) in the `slides` folder of the game. The launcher uses the newest one.
3. If Python is missing, install Python 3.10 or newer from python.org and tick **Add python.exe to PATH**. If Chrome is missing, close the black window, install Chrome and double-click again.
4. Double-click **start_cambridge.bat**. If Windows asks, click **More info**, then **Run anyway**, and **Allow** for cloudflared.
5. Check that the black window says READY with the build you expect (`Build 123 ` and the short commit hash) and prints **Join at: eugendimant.github.io/go** with a five-letter code. Go there once on a phone and type the code.
6. Type `test` and press Enter. Forty simulated laptops use the public link for two minutes, and the black window says whether it is ready for the room.
7. Type `rehearse` and press Enter. Thirty simulated students join the class and answer every question, so the results look as they will on the day. Type `new` to go back to an empty class.

**On the day**
1. Double-click **start_cambridge.bat** half an hour before the start and wait for READY. The projector may still be in use by the speaker before.
2. Connect the projector. Page 1 fills it as soon as Windows shows it as a second screen, and the private screen fills the laptop.
3. The forward button of the clicker runs the whole session: slides, join screen, questions, results, closing page.
4. Keep the black window open and the lid up. The laptop stays awake.

**Keys in the show**

| Key | What it does |
|---|---|
| Forward, Space, Page Down | The next step |
| Back, Page Up | One step back. A decision the room has seen never opens again |
| A page number, then Enter | Show that page. Forward plays its clicks and returns to where you were. Type the number again to go on from that page |
| S | On pages 1 and 2: another opening story in place of the park sign, or back. From page 3 on: swap the day-care decision for the spare one, or back. Before it opens |
| R | Play the picture again |
| B | Black screen. The next press brings the same picture back |
| T | Minutes planned and spent for each part, amber where you ran over. C copies the table |
| M | Opens the private screen again: what is up, what comes next, the clock, how many have answered, who was right |
| J | Puts address and code back above the question. They leave after the second result |
| H | Hides or shows what people wrote at the closing question |
| Click on a fix in the private screen | That fix fills the projector with the four questions under it. A second click, or forward, returns to all of them |
| Q | On the private screen only: short answers to likely questions about the page that is up. Again for all of them, a third time to close. They come with the slides |
| K | Takes page 9, 10 or 15 out of the running order. Works only when you are more than two minutes late |
| F | Full screen on and off |

A small amber dot in the bottom right corner means that the session is more than two minutes behind the timetable (`clock` in the preset). With the private screen open, the dot stays off and the private screen says it. The private screen also shows every message for you, so the projector stays clean. Every key works in either window.

**How the room joins**
Everyone opens **eugendimant.github.io/go** and types the five letters on the screen. The address is the same in every class, the code is new each time. The QR code leads a phone straight in. The private screen (M) shows address and code all session, for latecomers. Someone who joins after the first question opens shows as Participant N unless they set a name there.

**If something goes wrong**
- **No way in after a minute and a half:** the network of the building holds the public link back. The black window and the private screen say so. Put this laptop on a phone's hotspot. The way in opens by itself, and the students stay on their own network.
- **Nobody gets in at all:** forward runs the whole session as a talk. The answers to choose from stand on the projector, each result shows the study alone, and the screens that show nothing but the room are left out.
- **A clicker's start and stop buttons:** the show keeps the full screen and never loads again. Only **F** leaves the full screen.
- **"Click here once" on the private screen:** the clicker is in another window. One click on the private screen brings it back.
- **Show closed:** it opens again by itself at the same place.
- **Show or private screen on the wrong screen:** click the black window and press **Enter** once. Both open again where they belong.
- **Two separate windows wanted:** type `console` and press Enter. The instructor console opens, with **Projector view** on the right.
- **A long address on the projector** (four words and `.trycloudflare.com`): the short one did not answer. The long one leads straight into the class, and the short one comes back by itself.
- **No internet at the start:** the slides open all the same. The way in appears on the projector as soon as there is a connection.
- **THE PUBLIC LINK STOPPED, or the game stopped or froze:** both start again by themselves within about half a minute. A second link stands by, laptops that have joined change over to it, and every answer is kept.
- **Black window closed, or the laptop restarted:** double-click again. Once five people have joined, the class carries on with the same code and every answer, and the laptops in the room find it by themselves within about a minute. To start afresh instead, type `new`.
- **Ctrl+C in the black window** does nothing on Windows. Only `quit` ends the class.
- **The slides cannot be read** (Dropbox has not loaded them): those of the last start open.
- **Double-clicked twice:** the second one only brings the show back.

Answers sit in a temporary folder that is removed when you type `quit`. If you close the black window with its X, the folder stays for a few hours, so that the class can carry on, and a later launch removes it. One page about each class stays in the folder `class records` beside the game folder: what the room answered and the fixes people named, without names.
