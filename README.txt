# Smart ATM Banking System (Tkinter)

## Run
1. Extract this ZIP.
2. Open the extracted `Smart_ATM_With_Logos` folder in VS Code.
3. Run `python main.py` in the VS Code terminal.

## Logos
At startup, `main.py` attempts to download logo PNG files into `assets/logos/`.
The app uses available logo files beside provider names in the wallet/bank picker.
If a logo URL is unavailable or the computer is offline, that provider remains
selectable and displays a small LOGO placeholder. You can add a correctly named
PNG file to `assets/logos` and restart the app.

## Important
This is a learning/demo simulation. Deposits and withdrawals only update the
local SQLite database. No real money is sent to or received from any bank or
wallet. Real payment processing requires authorized provider APIs and secure
server-side integration.
