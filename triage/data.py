"""Synthetic IT tickets. Every name, email, phone number and ID is made up."""
import random

ISSUES = {
    "Network": [
        "The VPN disconnects every ten minutes",
        "Wifi is very slow on the third floor",
        "I cannot reach the internal website from the office network",
        "The internet connection drops during video calls",
        "VPN shows a connection timeout when working from home",
        "No internet through the wall network port at my desk",
        "The wifi signal keeps dropping in the meeting room",
        "File server is unreachable over the VPN",
        "Network drive is slow to open from the branch office",
        "DNS errors appear when opening any internal website",
        "The branch office lost its network connection",
        "Guest wifi does not give visitors an internet connection",
        "The office network is down for the whole department",
        "The router in the branch office keeps restarting",
        "My laptop cannot find the office wifi",
        "VPN is connected but internal websites do not open",
        "The internet is very slow for everyone today",
        "Video calls lag because the connection is unstable",
        "The network cable port in the lab has no connection",
        "The firewall blocks a website we need for work",
    ],
    "Hardware": [
        "My laptop screen is flickering",
        "The printer on our floor has a paper jam",
        "Laptop battery drains within one hour",
        "The keyboard has several keys that do not work",
        "My monitor stays black when I plug in the cable",
        "The docking station does not charge my laptop",
        "The mouse stopped working and needs a replacement",
        "The laptop fan is loud and the laptop gets very hot",
        "The printer prints blank pages and needs new toner",
        "My headset microphone is broken",
        "The laptop will not turn on even with the charger plugged in",
        "The monitor cable is damaged and the screen flickers",
        "The laptop charger is broken",
        "The projector in the meeting room does not turn on",
        "The laptop speaker makes no sound",
        "The USB port on my laptop is damaged",
        "The scanner does not feed paper",
        "I dropped my laptop and the screen is cracked",
        "The webcam is not working on my laptop",
        "The desktop computer makes a loud noise and will not turn on",
    ],
    "Software": [
        "Excel crashes when I open a large file",
        "Outlook freezes after the latest update",
        "Please install the new version of the accounting application",
        "The payroll application shows an error when I save a report",
        "Teams crashes at startup after the update",
        "The application licence has expired and needs renewal",
        "Word freezes when I save a document",
        "The browser extension stopped working after an update",
        "I need the PDF editor installed on my laptop",
        "The reporting application shows an error on export",
        "Excel shows a licence error when it starts",
        "The accounting application crashes when printing a report",
        "The CRM application is very slow after the update",
        "Please update the browser to the latest version",
        "PowerPoint crashes when I open a presentation",
        "The email application does not start",
        "The database application closes with an error message",
        "The Windows update failed with an error",
        "I need a licence for the design application",
        "The calendar in Outlook does not show new meetings",
    ],
    "Access": [
        "I forgot my password and my account is locked",
        "Please give me access to the finance shared folder",
        "My account was locked after too many login attempts",
        "The new team member needs an account and login",
        "I need permission to view the sales dashboard",
        "The MFA code is not accepted when I login",
        "Please reset my password for the payroll login",
        "I get access denied when opening the shared folder",
        "Please remove access for an employee who left",
        "My login stopped working after I changed my password",
        "I need admin permission for the project folder",
        "I have a new phone and need MFA reset for my account",
        "Please create an account for a new contractor",
        "My password expired and I cannot login",
        "I need access to the HR system",
        "I have the wrong permission in the project system",
        "Please unlock my user account",
        "The login page says my user name is not valid",
        "Please add me to the marketing group so I can view the files",
        "I no longer have access to the team mailbox",
    ],
}
TEAMS = sorted(ISSUES)

_FIRST = ["Nimal", "Kavya", "Arjun", "Dilani", "Farah", "Suresh", "Maya", "Ruwan"]
_LAST = ["Perera", "Silva", "Kumar", "Fernando", "Rahman", "Jayasuriya"]
_CONTEXT = [
    "It started this morning.", "It is blocking my work.", "I already restarted.",
    "Other colleagues have the same problem.", "This is urgent for month end.",
    "It happened twice this week.", "",
]


def generate(per_issue: int = 8, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for team, issues in ISSUES.items():
        for number, issue in enumerate(issues):
            for _ in range(per_issue):
                name = f"{rng.choice(_FIRST)} {rng.choice(_LAST)}"
                email = name.lower().replace(" ", ".") + "@example.com"
                contact = rng.choice([
                    f"Email me at {email}.",
                    f"Call me on 07{rng.randint(0, 8)} 555 {rng.randint(1000, 9999)}.",
                    f"My staff ID is EMP-{rng.randint(10000, 99999)}.",
                    "",
                ])
                text = " ".join(
                    p for p in [issue + ".", rng.choice(_CONTEXT), contact, f"Regards, {name}"] if p
                )
                # 'issue_id' lets us keep all copies of one issue on the same side of the split.
                rows.append({"issue_id": f"{team}-{number}", "requester": name,
                             "text": text, "team": team})
    rng.shuffle(rows)
    return rows


def split(rows: list[dict], holdout_per_team: int = 5, seed: int = 42):
    """Hold out whole issues, so the test set only has issues the model never saw."""
    rng = random.Random(seed)
    held_out = set()
    for team in TEAMS:
        ids = sorted({r["issue_id"] for r in rows if r["team"] == team})
        held_out.update(rng.sample(ids, holdout_per_team))
    return ([r for r in rows if r["issue_id"] not in held_out],
            [r for r in rows if r["issue_id"] in held_out])
