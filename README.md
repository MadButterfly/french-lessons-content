# French lessons

The lessons of a small French-learning app. The app downloads them and keeps a copy on the phone, so it works offline.

Each file in `lessons/` is one lesson. After every change on `main` GitHub checks all the lessons, joins them into one
`lessons.json` and publishes it. If something is wrong, the Actions tab shows what, and the app keeps the old lessons.

- `id` is the file name without `.json`. Never change it: progress in the app belongs to it.
- `order` is 1, 2, 3 and so on without gaps, and `afterLesson` is the `id` of the lesson before (`null` for the first).
- A new lesson needs 6 to 8 `keyWords`, used in its text and in no other lesson, and 2 key words from earlier lessons in its text.
- French needs a no-break space before `! ? : ;` in titles, topics and examples.
- Everything here is public: no song lyrics, no personal details.

To check on a computer: `python3 build.py --version 1 --out site`

The version number is the number of the Actions run, and the app only takes a higher one. So:

- to go back to older lessons, undo the change with a new commit; don't re-run an old run in the Actions tab;
- don't rename `publish.yml` and don't recreate this repository: the numbers would start again and the app would ignore them.
