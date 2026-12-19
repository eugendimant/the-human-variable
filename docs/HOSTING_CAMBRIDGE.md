# Putting the game online for Cambridge (Render)

1. Go to https://render.com and sign up with your GitHub account. Add a payment card: this is a small paid plan (Starter, about US$7 a month plus a 1 GB disk), so it never sleeps.
2. In the Render dashboard click **New**, then **Blueprint**.
3. Pick the repository **eugendimant/the-human-variable** and the branch **master**. Render reads the file `render.yaml` and shows one service called **thv-cambridge** in Frankfurt.
4. Render asks for two values. In **THV_INSTRUCTOR_PASSCODE** type a passcode only you know and write it down. Leave **GEMINI_API_KEY** empty.
5. Click **Apply** (the button may read **Deploy Blueprint**).
6. Wait until the service shows a green **Live** label, usually a few minutes.
7. Open https://thv-cambridge.onrender.com/classroom
8. Type a session name, choose **Rules, messages and incentives** under Session sequence, enter your passcode, click **Create the session**.
9. Click **Projector view**. The screen shows the code, the join link and a QR code. Keep this one browser tab open for the whole class.

Check the day before: open the link on your phone and join once. If the name Render gives differs from thv-cambridge.onrender.com, use the address Render shows. The join link on screen follows it.
