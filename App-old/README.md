# 🪦 TOMBSTONE: Dead Code & Ghost Dependency Exorcist
*Autonomous Code Purging with Kiro Spec-Driven Zero-Regression Guarantees*

> **"Scare me, then make it easy."** — Floor Mesters, Sr. Manager UX, Kiro  
> **"Show me how you used specs, steering and hooks to get there, not just the final result."** — Geethanjali Jayakumar Uma, Kiro Specialist TAM, AWS  
> **"Create things that outlive the hackathon."** — Sameer Ali, Creator, coding.kitty  

---

## ⚡ The 30-Second Elevator Pitch
Every mature codebase is haunted. Legacy functions from past emergency sprints and forgotten zombie packages lurk in silence. Developers fear deleting them because "something might break in production."

**Tombstone** cures this fear. It is a gothic terminal application (TUI) and autonomous code exorcist powered by **Kiro**. Tombstone scans your repository AST for uncalled functions and zombie dependencies, assesses dynamic reflection risks using **Kiro Steering Guidelines**, executes **Kiro Pre/Post-Flight Hooks** to run safety suites, and autonomously buries dead code with an **Auto-Resurrection safety net**.

---

## 👻 How Tombstone Answers the Judges

### 1. "Show me how you used specs, steering, and hooks" (Geethanjali Jayakumar Uma & Dustin Ellis)
The core architecture of Tombstone lives inside the `/.kiro` root directory:
- **`/.kiro/specs/dead_code_exorcism.md`**: Defines formal Blast Radius scoring, AST boundary calculations, dynamic reflection risk matrices, and regression verification rules.
- **`/.kiro/steering/safety_and_exorcism.md`**: Implements the *Zero Breaking Changes Rule*, steering the AI agent to refuse deletion if dynamic reflection risk (`getattr`, `globals()`) is detected without manual approval.
- **`/.kiro/hooks/pre_exorcism.sh`**: Runs baseline test suites and takes shadow safety snapshots before any surgical AST removal begins.
- **`/.kiro/hooks/post_exorcism.sh`**: Re-executes the regression suite after code pruning. If any test fails, it triggers **Auto-Resurrection** (instant rollback) so your build never breaks.

### 2. "Scare me, then make it easy" (Floor Mesters)
Tombstone blends gothic horror aesthetics with effortless UX:
- **The Scare:** Terrifying terminal visuals (skull art, ectoplasm green & blood red highlights) displaying the horrifying weight of your technical debt (*Necrosis Score*, *Zombie Packages*).
- **The Mischief:** Humorous, customized digital epitaphs composed for every dead function (e.g., *"Here lies def calculate_tax_2021 — conceived in panic, abandoned for 730 days. May the Garbage Collector grant you eternal peace"*).
- **The Ease:** One single key to scan, one command to safely exorcise. No cognitive overload.

### 3. "Things that outlive the hackathon" (Sameer Ali & Vivek Velso)
Tombstone is an open-source developer tool distributed as a standalone CLI and GitHub Action. It is designed to be added to CI pipelines to continuously prevent technical debt buildup across the open-source ecosystem.

---

## 🛠️ Built With
- **Kiro Agent Framework**: Autonomous Specs, Steering Guidelines, and Lifecycle Hooks.
- **Python 3.9+ AST**: Deep static abstract syntax tree analysis and call-graph mapping.
- **Rich & Typer**: Gothic-themed terminal user interface with interactive tables and progress spinners.
- **Pytest**: Automated test suite regression verification.

---

## 🚀 Quickstart & Demo

### 1. Installation
Clone the repository and set up with `uv` or `pip`:
```bash
git clone https://github.com/your-username/tombstone.git
cd tombstone
pip install -e .
```

### 2. Run the Haunted Demo
We provide a pre-packaged haunted repository under `samples/haunted_repo/`:
```bash
# Step 1: Scan for wandering spirits and zombie dependencies
tombstone scan samples/haunted_repo

# Step 2: Perform the sacred exorcism rites
tombstone exorcise samples/haunted_repo

# Step 3: Inspect the digital cemetery of buried code
tombstone cemetery
```

---

## 📁 Repository Structure
```
.
├── .kiro/                       # ⚠️ Required by Kiro: Never in .gitignore!
│   ├── specs/                   # Formal AI specifications
│   │   └── dead_code_exorcism.md
│   ├── steering/                # Safety rules & agent persona
│   │   └── safety_and_exorcism.md
│   ├── hooks/                   # Pre and Post execution hooks
│   │   ├── pre_exorcism.sh
│   │   └── post_exorcism.sh
│   └── cemetery/                # Digital cemetery archives
├── pyproject.toml
├── README.md
├── samples/
│   └── haunted_repo/            # Contained haunted codebase for instant testing
│       ├── haunted_app.py
│       ├── test_haunted_app.py
│       └── requirements.txt
└── src/
    └── tombstone/               # Core application logic
        ├── cli.py
        ├── scanner.py
        ├── exorcist.py
        ├── epitaph.py
        └── ui/
            ├── theme.py
            └── graveyard_view.py
```

---

## 🔒 Security & Privacy
- **Zero API Keys in Codebase**: All configuration and test suites run locally.
- **Safe Rollback**: In case of regression, the shadow buffer automatically restores original code.
