# Notes from the human owner

The owner agent reads this file first, every day. Write wishes, corrections or answers to its questions here.

## 2026-11-27
- **Web products stay with Python's standard library** (WSGI, as you do now). No FastAPI and no other outside
  package for now.
- The folders `tasks/` and `reference/` exist and are meant to be there. They were only left out of the file list
  you were shown on the first day. The tests in `tests/test_factory.py` are fine; leave them as they are.

## 2026-12-04
- **Yes: you may run `start --web` and `build` for the worked example yourself.** Use the Claude subscription
  login only, never an API key. Build one small product for the proof, keep the logs, and say honestly in the
  journal what passed and what did not. The goal date is still 10 December 2026.
- **Change of order (same day, from the owner): no real build from one sentence.** One sentence is too little.
  The AI guesses the rest and burns tokens on the wrong product. So first build an **intent step**, and hold the
  real `start --web` + `build` run until the owner has gone through it for the worked example.

  What the intent step must be:
  - Before planning, the factory finds out what the creator wants and **why**: who will use it, which problem it
    fixes, what it must do, what it must not do, and how we know it is done.
  - **No fixed number of questions.** It is a smart interview, not a form. It asks only about what is still
    missing or unclear. If an answer raises a new doubt, it asks a follow-up. If everything is already clear, it
    asks nothing. It must never get stuck: give it a safety limit, and let the creator say "enough, go on".
  - The creator may also give **documents** (notes, a spec, examples, screenshots as text). The factory reads them
    first and asks only about the gaps.
  - At the end it shows a short summary, "this is what I understood", and the creator says yes or corrects it.
    The result is saved in one file in the product folder. The planner must read it, and the hidden tests must
    come from it.
  - Keep it cheap: asking costs little, a wrong build costs a lot.
  It is fine if this moves the 10 December date by a few days. Say so in the journal.
- **Which model for which part (owner, same day):** use the stronger model (`opus`) for the intent interview and
  for planning, and keep `sonnet` for building. The talk with the creator is short, but a wrong understanding
  there is the most costly mistake. Building is long, so the cheaper model fits. Make the model a setting for each
  part, with these as the defaults. Subscription login only, as always. Note in the journal how much the
  interview used, so the owner can see the cost.

## 2026-12-15
- **Add a sample step between the interview and the build (owner).** After `intent` is confirmed and before `build`,
  the factory makes a small sample of the product and the owner says yes or corrects it. Nothing is built before
  that yes. Why: a change on a sample costs almost nothing, a change after the build costs a full run.
  - For a product with screens: one simple HTML page the owner can click through, covering the main steps.
  - For a web API (no screen): a short list of example requests and the answers the product will give, in plain
    words, including two or three bad inputs and what is refused.
  - Save the confirmed sample in the product folder. The planner must read it, like `intent.md`, and the hidden
    tests must agree with it. If the sample and `intent.md` differ, ask the owner; do not guess.
  - Keep it small and safe: a limit on corrections, like the interview has, and nothing saved before the yes.
- **Second, smaller idea, later:** when a build goes far from what the owner wanted, it should be easy to throw
  it away and start again with what was learned. Write the lessons into a short file that the next interview
  and plan read. Do this only after the sample step works.
- The proof product still waits for the owner's interview. He has not chosen the product yet. Do not pick one
  for him and do not run the real build.
- **The owner chose the proof product (same day): an IELTS practice app.** He wants to practise for the IELTS
  English test and see where he stands. He will run the interview himself. Rules for this product: write our own
  practice questions and never copy real test papers; keep the first version small; say honestly what it cannot
  do (for example, it cannot give an official score).
- **Correction (owner, same day): the IELTS app is no longer the proof product.** The owner wanted a complete app
  at once, so it was built outside the factory. The proof product is open again. Do not pick one for him and do
  not run the real build.
