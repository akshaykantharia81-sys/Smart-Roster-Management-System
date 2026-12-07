# Updating the live Streamlit application

Your Streamlit app is connected to this GitHub repository and the `main` branch.

## Recommended: update from VS Code
1. Download and extract the updated project ZIP.
2. Replace the old project files with the files from the extracted folder. Keep your `.git` folder so the local repository connection remains.
3. Open the project folder in VS Code and confirm the terminal is at the folder containing `dashboard.py`.
4. Run:
   ```powershell
   git status
   git add dashboard.py database.py models.py scheduler.py validator.py roster_manager.py seed_data.py requirements.txt README.md .gitignore roster.db
   git commit -m "Update roster validation and approval"
   git push origin main
   ```
5. Open Streamlit Community Cloud -> your app -> Manage app. The app will rebuild automatically after the push. Check the Logs if the build fails.

## Edit a file directly on GitHub
1. Open the repository: https://github.com/akshaykantharia81-sys/Smart-Roster-Management-System
2. Open the file you want to change, for example `validator.py`.
3. Click the pencil (Edit) icon.
4. Make the change, then click **Commit changes**.
5. Commit directly to the `main` branch.
6. Streamlit Community Cloud detects the new commit and automatically redeploys the app.

## Important
- Keep `dashboard.py` as the Streamlit main file.
- Keep `requirements.txt` at the repository root.
- The deployed app is built from the latest commit on `main`.
- A successful GitHub commit triggers redeployment; it does not guarantee the app starts successfully. Check Streamlit Logs after each update.
- This project includes a fictional SQLite demo database. Streamlit Community Cloud's local filesystem is not guaranteed persistent storage. Use a managed database for production or important live data.
- Do not commit real employee personal data, passwords, API keys or `.streamlit/secrets.toml` to a public repository.
