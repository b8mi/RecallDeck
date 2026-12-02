RecallDeck
RecallDeck is a local-first spaced-repetition flashcard desktop app built with Python, Tkinter, and SQLite. Create multiple decks, review cards with a focused flip-card workflow, and let the SM-2 scheduler choose when each card should return.
Features
Multiple decks with descriptions and due-card counters
Flashcards with front, back, category, and comma-separated tags
Create, edit, search, and delete decks and cards
Focused review sessions with a flip-card interaction
Four review ratings: Again, Hard, Good, and Easy
SM-2 scheduling with an ease-factor floor of 1.3
Automatic due-date calculation
Session history, daily review counts, recall-rate statistics, and charts
JSON and CSV import/export
Keyboard shortcuts
SQLite storage on the local computer
Requirements
Python 3.10 or newer
Tkinter (included with most Python installations)
RecallDeck uses only the Python standard library. There are no third-party package dependencies, so `requirements.txt` is intentionally empty.
On some Linux distributions, Tkinter is installed separately:
```bash
sudo apt install python3-tk
```
Run
```bash
git clone https://github.com/your-username/RecallDeck.git
cd RecallDeck
python main.py
```
Review ratings and scheduling
RecallDeck uses the SM-2 interval progression:
Rating	SM-2 quality	Result
Again	0	Resets the repetition streak and schedules the card for tomorrow
Hard	3	Counts as a successful recall with a reduced ease factor
Good	4	Standard successful recall
Easy	5	Successful recall with an increased ease factor
For successful repetitions, the initial intervals are 1 day and 6 days. Later intervals are calculated from the previous interval and the updated ease factor. The ease factor is never allowed to fall below 1.3.
A card becomes due when its stored due date is today or earlier. Study sessions queue the cards that are due when the session starts. Each answer is written to the review log and updates the card schedule in a single SQLite transaction.
Keyboard shortcuts
Shortcut	Action
`Space`	Reveal the answer during a study session
`1`	Rate Again
`2`	Rate Hard
`3`	Rate Good
`4`	Rate Easy
`Ctrl + N`	Add a card while in the Card Library
`Ctrl + F`	Focus card search while in the Card Library
Local data
The SQLite database is stored at:
Windows: `%USERPROFILE%\.recalldeck\recalldeck.sqlite3`
macOS/Linux: `~/.recalldeck/recalldeck.sqlite3`
The database is created automatically on first launch. Decks, cards, review logs, and study sessions remain on the device unless you export them.
Import and export
Open the Card Library, select a deck, and use Import or Export.
JSON exports include deck metadata, card content, tags, categories, and scheduling state.
CSV exports include card content and scheduling fields.
Imported cards are added to the currently selected deck. Invalid rows without both a front and back are skipped.
Project structure
```text
RecallDeck/
├── main.py
├── recalldeck/
│   ├── __init__.py
│   ├── app.py
│   ├── database.py
│   └── scheduler.py
├── README.md
├── requirements.txt
└── .gitignore
```
Notes
Deleting a deck also deletes its cards, study sessions, and review history.
Deleting an individual card removes its review history.
The application does not require an account or network connection.
