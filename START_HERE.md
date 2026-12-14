# Run DevQuest in your CS50 Codespace

This archive contains a folder named `project`. Keep it separate from your weekly assignments. If you already have a folder with that name, extract into another new folder instead of overwriting your existing work.

1. Download `DevQuest.zip` to your PC.
2. In your Codespace's left Explorer panel, upload the ZIP into the workspace root (the same level as `finance`, `movies`, etc.). Drag and drop the ZIP there, or right-click the workspace root and select Upload.
3. In the bottom terminal, run these commands one at a time:

```bash
cd
unzip DevQuest.zip
cd project
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
flask --app app seed-demo
flask --app app run
```

4. Open the preview for the Flask server's port, normally 5000. Do not use `http-server` for this application.
5. Sign in with `demo` / `DevQuestDemo!2026`, or create your own account. The demo account is separate from accounts you create and contains sample data only.

The database is created automatically inside `instance/`. Do not delete that directory if you want to keep your work. Your passwords are hashed; the app never needs a real Roblox, GitHub or edX password. Choose a separate password.

To stop the server, click the terminal and press Ctrl+C. To restart later:

```bash
cd
cd project
flask --app app run
```

## First things to try

- Open Cultivation World and move a task with its status menu and Move button.
- On a desktop, also drag a card into another column. Both controls save the change.
- Add a milestone, then attach a task to it from the task editor.
- Edit a task's priority, date and description.
- Use All tasks to search and filter work.
- Export a project's tasks as CSV.
- Create a second account: it should see an empty, private workspace.
- Try the layout on a narrow browser window.
- Refresh or restart Flask to confirm that saved work remains.

## Troubleshooting

- `No such file or directory`: use `pwd` and `ls`. You need to be inside the folder containing `app.py`.
- `No module named flask`: run `python -m pip install -r requirements.txt` in that folder.
- `Address already in use`: stop your previous Flask server with Ctrl+C. Alternatively run `flask --app app run --port 5001` and preview port 5001.
- `Your form expired`: refresh the page and submit the form again. This is the CSRF protection doing its job.
- Upload link opens a preview instead of downloading: use the saved-file download action, or select the existing ZIP on your PC when uploading to Codespaces.

## Before considering course submission

This is an AI-assisted implementation, not evidence that the work is entirely your own. Read and understand the code, make your own substantive design and implementation contributions, and follow CS50's final-project authorship rules. The source comments and README disclose the assistance.

The README is a draft. Replace the video placeholder, describe your actual changes and testing, and record your own demonstration. There is no video or form submission included in this package. Do not run submit50 until those parts are complete and you have reviewed the course's current instructions.
