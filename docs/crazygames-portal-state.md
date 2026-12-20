# CrazyGames portal: state and handover

Written 20 Dec 2026, 15:35 EET by the task agent that did the SDK work and the submission
drive. Every line below was read from the live portal that afternoon. Nothing here lives only
in a transcript, and the draft IDs are the ones the portal shows today.

## 1. Account and sign-in

- `developer.crazygames.com`, the user's own developer account. Email `paselabdallah4@gmail.com`,
  verified. Vault entry for the browser sign-in: **CrazyGames Developer (Basel)**.
- **There is no change-password screen in the portal.** Account nav is Profile and Billing only.
  Profile holds Display name, social links, contact name, Email and email preferences. Nothing
  else. `/profile/security`, `/profile/password`, `/profile/settings`, `/account` and
  `/profile/account` all render a blank page.
- Auth is Firebase. The verify and reset links are
  `developer.crazygames.com/__/auth/action?mode=...&oobCode=...`. So the only way to change the
  password is: sign out, "I forgot my password", enter the address on `/password-reset`, open the
  reset link from the mailbox, set the new password, "Password changed". Rotated this way on
  20 Dec 2026 and confirmed by signing in again with the new password.
- Email-verification state is readable from the browser's Firebase IndexedDB record
  (`firebaseLocalStorageDb` -> `firebaseLocalStorage` -> `value.emailVerified`). It is `true`.
  Do not print that record: it also holds the refresh tokens.

## 2. The four games on the portal

| Game | Portal status | Submission ID | Notes |
|---|---|---|---|
| Snareway | Draft | `9aa32982-9c77-4f36-8339-b4207d9fbc12` | current OVERTIME build (QA preview opens on COURSE 4). First in the queue. |
| Shift Change | Draft | `3da6315f-6122-4b32-ac54-a119a67f5ff0` | current build. Third in the queue. |
| Full Tray | Draft | `12b4983b-eb83-4792-9c9c-0dfbd89ce029` | current build. Second in the queue. |
| Hold Still | Awaiting review, "Pending build/art update" | `7949af33-aa74-4b0e-b704-5b6155334435` | build `9e91e4c0-7ba5-406a-8199-d4ff398a1e74` submitted 18 Dec 20:41. Not ours to act on. |

The Trap draft `096209a0-03e6-4f0d-9ba4-88e1c44289e5` was deleted on 20 Dec at the user's
instruction. Deletion is permanent.

**"Pending build/art update" is their own queue, not a request to us.** Hold Still has two art
versions: `292376d3-922c-4c2f-ba2d-06f2a883ce3b` PUBLISHED and
`b22688f4-957a-4d85-92f5-85002843f70f` (18 Dec 21:01) AWAITING REVIEW. The newer art version is
still in their review while the build is already submitted. It does not block the review.

**Settings already applied to all three drafts:** Progress Save = SDK Data Module, the
mute-audio checkbox ticked, Mobile ticked, Multiplayer unticked, Orientation BOTH.

## 3. What actually blocks submission

- **21 Dec to 10 Jan:** no new submissions from accounts that have not yet basic launched or
  fully launched a game. Games already in review keep being processed, and drafts can still be
  edited. Submissions reopen 10 Jan. The banner sits on My Games.
- **Only one game may be awaiting review or in Basic Launch at a time.** Hold Still's review has
  to come back before the first draft can go in.
- **While a draft is blocked, the Details step (3) and Submit (4) are unreachable.** The page
  offers only "Delete all files", "Discard draft" and "Go to QA". That is why the three drafts
  carry their settings but no Details text: Details is filled at the moment the door opens, not
  before.
- QA preview does work while blocked: "Go to QA" opens the uploaded build from
  `*.game-files.crazygames.com` with `env: "crazygames"` and the SDK initialized.

## 4. When the door opens

Order: **Snareway, then Full Tray, then Shift Change.** Snareway first because its first thirty
seconds cannot be failed (training area), which matters most for a fair human review.

Per game: open the draft, fill Details from `docs/crazygames-submission-package.md` (name, short
description, full description, tags, controls), get that game's covers and screenshots from the
user (8 cover sizes, screenshots, both preview videos; the user sends them one game at a time),
then submit. Wait for the review before starting the next one, because only one may hold the
slot.

## 5. Rules that bite

- No cross-promotion and no links to other sites inside a game.
- The name cannot change after submission and must match the in-game title.
- Progress Save must be SDK Data Module, or the data module throws `dataModuleDisabled` and cloud
  saves fall back to localStorage without telling anyone.

## 6. SDK state in the builds (done and verified)

Each build has one bridge object (`var CG`) and one external tag
`https://sdk.crazygames.com/crazygames-sdk-v3.js`. `muteAudio` is respected (Shift Change
creates no AudioContext, Snareway suspends its context, Full Tray takes its master gain to 0),
`gameplayStart`/`gameplayStop` and `loadingStart`/`loadingStop` fire, midgame ads run on level
transitions with `adError` and ad-block handling, and saves go through the data module with a
localStorage fallback.

- Shift Change: https://yallarussi.github.io/shift-change/ (repo `shift-change`)
- Snareway: https://yallarussi.github.io/ops/games/trap-course/ (this repo)
- Full Tray: https://tray-rush-7t9.pages.dev/ (repo `full-tray`, Cloudflare Pages is the source
  of truth)

The GameDistribution lane is closed. Its variants sit untouched at the `/gd/` paths of the same
three sites and nothing was uploaded to GameDistribution.
