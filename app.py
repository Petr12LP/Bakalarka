import streamlit as st
import copy
import random

st.set_page_config(page_title="Online Sudoku", layout="centered")

# Rozměry jednoho bloku (počet řádků p, počet sloupců q); rozměr celé mřížky je pak N = p * q
GRID_CONFIGS = {
    "Klasické 9×9 (bloky 3×3)": (3, 3),
    "Obdélníkové 6×6 (bloky 2×3)": (2, 3),
    "Shidoku 4×4 (bloky 2×2)": (2, 2),
}

# Kolik procent políček se generátor pokusí z hotové tabulky smazat
DIFFICULTIES = {
    "Lehké": 0.45,
    "Střední": 0.60,
    "Těžké (maximální redukce)": 1.0,
}


def is_valid_move(board, r, c, num, block_r, block_c):
    """
    Pomocná funkce pro brute-force: ověří, zda lze číslo 'num' zapsat na pozici (r, c)
    bez porušení pravidel v řádku, sloupci a bloku. Složitost: O(N).
    """
    n = len(board)
    for i in range(n):
        if board[r][i] == num or board[i][c] == num:
            return False

    # Levý horní roh příslušného bloku (block_r x block_c) pomocí celočíselného dělení
    br = block_r * (r // block_r)
    bc = block_c * (c // block_c)
    for i in range(br, br + block_r):
        for j in range(bc, bc + block_c):
            if board[i][j] == num:
                return False
    return True


def solve_bruteforce(board, block_r, block_c, randomize=False):
    """
    Klasický brute-force řešič.
    Prochází mřížku sekvenčně po řádcích, do prvního volného pole zkouší dosadit
    čísla 1..N a při kolizi se rekurzivně vrací (backtrack).
    """
    n = len(board)
    for r in range(n):
        for c in range(n):
            if board[r][c] == 0:
                # Při generování pořadí čísel zamícháme, jinak by z prázdné tabulky vzniklo pokaždé stejné řešení
                nums = list(range(1, n + 1))
                if randomize:
                    random.shuffle(nums)
                for num in nums:
                    if is_valid_move(board, r, c, num, block_r, block_c):
                        board[r][c] = num
                        if solve_bruteforce(board, block_r, block_c, randomize):
                            return True
                        board[r][c] = 0  # slepá větev, návrat do původního stavu
                return False
    return True


# Generátor zadání: nejdřív vyplní prázdnou tabulku a pak z ní náhodně odebírá čísla
def generate_sudoku(block_r, block_c, remove_ratio=1.0):
    n = block_r * block_c
    solution = [[0] * n for _ in range(n)]
    solve_bruteforce(solution, block_r, block_c, randomize=True)

    puzzle = copy.deepcopy(solution)
    cells = [(r, c) for r in range(n) for c in range(n)]
    random.shuffle(cells)

    target_removals = int(len(cells) * remove_ratio)
    removed = 0

    for r, c in cells:
        if removed >= target_removals:
            break

        backup = puzzle[r][c]
        puzzle[r][c] = 0

        # Ověření jednoznačnosti: víme, že s číslem 'backup' řešení existuje,
        # tak zkusíme dosadit všechna ostatní čísla. Pokud některé projde, vznikla by 2 řešení.
        has_alternative = False
        for other_num in range(1, n + 1):
            if other_num == backup:
                continue
            if is_valid_move(puzzle, r, c, other_num, block_r, block_c):
                # Testujeme na kopii, protože řešič mění pole přímo (in-place)
                test_board = copy.deepcopy(puzzle)
                test_board[r][c] = other_num
                if solve_bruteforce(test_board, block_r, block_c, randomize=False):
                    has_alternative = True
                    break

        # Pokud by smazáním vzniklo druhé řešení, číslo vrátíme zpět
        if has_alternative:
            puzzle[r][c] = backup
        else:
            removed += 1

    return puzzle, solution


# Vygeneruje novou hru podle zvoleného rozměru a obtížnosti a uloží ji do session_state
def start_new_game(grid_label, diff_label):
    b_r, b_c = GRID_CONFIGS[grid_label]
    ratio = DIFFICULTIES[diff_label]
    puzzle, solution = generate_sudoku(b_r, b_c, ratio)
    n = b_r * b_c

    st.session_state.grid_label = grid_label
    st.session_state.diff_label = diff_label
    st.session_state.block_r = b_r
    st.session_state.block_c = b_c
    st.session_state.initial_board = puzzle
    st.session_state.board = copy.deepcopy(puzzle)
    st.session_state.solution = solution
    # 2D pole množin pro poznámky kandidátů v jednotlivých buňkách
    st.session_state.notes = [[set() for _ in range(n)] for _ in range(n)]
    st.session_state.notes_mode = False
    st.session_state.selected_num = 1  # 1..N = vkládané číslo, 0 = guma, -1 = jen označení řádku/sloupce
    st.session_state.active_cell = None


# Inicializace stavu při prvním načtení stránky.
# Řešení si spočítáme hrubou silou jen jednou na začátku a uložíme do session_state,
# abychom ho nemuseli přepočítávat při každém kliknutí hráče.
if "board" not in st.session_state:
    start_new_game("Klasické 9×9 (bloky 3×3)", "Střední")

# Zkratky pro aktuální rozměry mřížky a zadání uložené v paměti
BLOCK_R = st.session_state.block_r
BLOCK_C = st.session_state.block_c
N = BLOCK_R * BLOCK_C
INITIAL_BOARD = st.session_state.initial_board


# Zjistí, která čísla (1..N) už jsou v tabulce kompletně a správně vyplněná
def get_completed_numbers(board, solution):
    completed = set()
    for num in range(1, N + 1):
        count = sum(
            1 for r in range(N) for c in range(N)
            if board[r][c] == num and solution[r][c] == num
        )
        if count == N:
            completed.add(num)
    return completed


def select_tool(num):
    # Opakované kliknutí na aktivní lupu zruší zvýraznění řádku a sloupce
    if num == -1 and st.session_state.selected_num == -1:
        st.session_state.active_cell = None
    # Při výběru gumy nebo lupy vypneme režim poznámek
    if num in (0, -1):
        st.session_state.notes_mode = False
    st.session_state.selected_num = num


def toggle_notes():
    st.session_state.notes_mode = not st.session_state.notes_mode
    # Pokud byl vybraný nástroj guma nebo lupa, přepneme rovnou na první volné číslo
    if st.session_state.notes_mode and st.session_state.selected_num in (0, -1):
        completed = get_completed_numbers(st.session_state.board, st.session_state.solution)
        available = [x for x in range(1, N + 1) if x not in completed]
        if available:
            st.session_state.selected_num = available[0]


def cell_clicked(r, c):
    st.session_state.active_cell = (r, c)
    tool = st.session_state.selected_num

    # Původní čísla ze zadání jsou uzamčená, povolíme na nich jen zvýraznění kříže
    if tool == -1 or INITIAL_BOARD[r][c] != 0:
        return

    # Guma smaže jak hlavní číslo, tak všechny poznámky v políčku
    if tool == 0:
        st.session_state.board[r][c] = 0
        st.session_state.notes[r][c].clear()
        return

    # Režim poznámek: do prázdného pole přidává/odebírá malé číslo kandidáta
    if st.session_state.notes_mode:
        if st.session_state.board[r][c] == 0:
            if tool in st.session_state.notes[r][c]:
                st.session_state.notes[r][c].remove(tool)
            else:
                st.session_state.notes[r][c].add(tool)
        return

    # Klasický zápis velkého čísla (opětovné kliknutí stejným číslem buňku vymaže)
    if st.session_state.board[r][c] == tool:
        st.session_state.board[r][c] = 0
    else:
        st.session_state.board[r][c] = tool
        st.session_state.notes[r][c].clear()
        # Automaticky promažeme napsané číslo z poznámek v daném řádku, sloupci a bloku
        for i in range(N):
            st.session_state.notes[r][i].discard(tool)
            st.session_state.notes[i][c].discard(tool)
        br = BLOCK_R * (r // BLOCK_R)
        bc = BLOCK_C * (c // BLOCK_C)
        for i in range(br, br + BLOCK_R):
            for j in range(bc, bc + BLOCK_C):
                st.session_state.notes[i][j].discard(tool)


# Poskládá z aktivních poznámek kompaktní mini mřížku (např. 3x3)
def format_cell_notes(cell_notes):
    lines = []
    for ir in range(BLOCK_R):
        row_chars = []
        for ic in range(BLOCK_C):
            num = ir * BLOCK_C + ic + 1
            row_chars.append(str(num) if num in cell_notes else "\u00A0")
        lines.append("".join(row_chars))
    return "\n".join(lines)


def find_mistakes(board, solution):
    mistakes = set()
    for r in range(N):
        for c in range(N):
            val = board[r][c]
            if val != 0 and val != solution[r][c]:
                mistakes.add((r, c))
    return mistakes


def build_dynamic_grid_css(mistakes):
    # Dynamické sestavení CSS pro podbarvení buněk podle jejich aktuálního stavu
    rules = ["""
    div.stButton > button {
        width: 100%;
        height: 56px;
        padding: 0px !important;
        border-radius: 8px !important;
        overflow: hidden !important;
        transition: all 0.1s ease-in-out !important;
    }
    div.stButton > button p,
    div.stButton > button span {
        font-size: 1.55rem !important;
        font-weight: 800 !important;
        line-height: 1 !important;
        margin: 0 !important;
        font-family: system-ui, -apple-system, sans-serif !important;
    }
    """]

    active_r, active_c = st.session_state.active_cell if st.session_state.active_cell else (-1, -1)
    sel_num = st.session_state.selected_num

    for r in range(N):
        for c in range(N):
            val = st.session_state.board[r][c]
            has_notes = (val == 0 and len(st.session_state.notes[r][c]) > 0)
            is_fixed = INITIAL_BOARD[r][c] != 0
            is_player = (val != 0 and not is_fixed)
            in_crosshair = (r == active_r or c == active_c)
            is_active_cell = (r == active_r and c == active_c)
            is_num_match = (val != 0 and sel_num in range(1, N + 1) and val == sel_num)
            is_mistake = (r, c) in mistakes

            # Základní barvy: zadání vs. tah hráče vs. prázdné pole
            if is_fixed:
                bg, fg, border = "#e2e8f0", "#0f172a", "#94a3b8"
            elif is_player:
                bg, fg, border = "#dbeafe", "#1e3a8a", "#60a5fa"
            else:
                bg, fg, border = "#ffffff", "#334155", "#cbd5e1"

            # Zvýraznění zakliknutého řádku a sloupce
            if in_crosshair:
                if is_fixed:
                    bg, fg, border = "#fde68a", "#0f172a", "#d97706"
                elif is_player:
                    bg, fg, border = "#38bdf8", "#082f49", "#0284c7"
                else:
                    bg, fg, border = "#fef9c3", "#334155", "#eab308"

            # Zvýraznění všech výskytů právě zvoleného čísla
            if is_num_match:
                if is_fixed:
                    bg, fg, border = "#334155", "#ffffff", "#0f172a"
                else:
                    bg, fg, border = "#4f46e5", "#ffffff", "#312e81"

            # Chyba oproti předpočítanému řešení má nejvyšší prioritu (červené zvýraznění)
            box_shadow = "none"
            if is_mistake:
                bg, fg, border = "#ef4444", "#ffffff", "#991b1b"
                box_shadow = "0 0 0 2px #dc2626"

            outline = "3px solid #0f172a" if is_active_cell else "none"

            # Vyšší specifita selektoru (div.stButton.st-key-cell_r_c), aby spolehlivě přebila 1.55rem
            note_css = ""
            if has_notes:
                note_css = f"""
                div.stButton.st-key-cell_{r}_{c} > button p,
                div.stButton.st-key-cell_{r}_{c} > button span,
                .st-key-cell_{r}_{c} div.stButton > button p,
                .st-key-cell_{r}_{c} div.stButton > button span {{
                    font-size: 0.58rem !important;
                    font-weight: 700 !important;
                    line-height: 1.05 !important;
                    letter-spacing: 2px !important;
                    padding-left: 2px !important;
                    white-space: pre !important;
                    font-family: 'Courier New', Courier, monospace !important;
                }}
                """

            rules.append(f"""
            .st-key-cell_{r}_{c} button {{
                background-color: {bg} !important;
                color: {fg} !important;
                border: 2px solid {border} !important;
                box-shadow: {box_shadow} !important;
                outline: {outline} !important;
            }}
            .st-key-cell_{r}_{c} button p,
            .st-key-cell_{r}_{c} button span {{
                color: {fg} !important;
            }}
            {note_css}
            """)

    return "<style>" + "\n".join(rules) + "</style>"


# Zjistíme hotová čísla a pokud bylo právě dokončeno aktivní číslo, přepneme na další volné
completed_nums = get_completed_numbers(st.session_state.board, st.session_state.solution)
all_completed = (len(completed_nums) == N)

if st.session_state.selected_num in completed_nums:
    remaining = [x for x in range(1, N + 1) if x not in completed_nums]
    st.session_state.selected_num = remaining[0] if remaining else -1
    if all_completed:
        st.session_state.notes_mode = False

current_mistakes = find_mistakes(st.session_state.board, st.session_state.solution)
st.markdown(build_dynamic_grid_css(current_mistakes), unsafe_allow_html=True)

st.title("Online Sudoku")

# Ovládací lišta pro výběr rozměru a generování nového zadání
gen_col1, gen_col2, gen_col3 = st.columns([2, 2, 1.5], vertical_alignment="bottom")

with gen_col1:
    selected_grid = st.selectbox(
        "Rozměr mřížky:",
        options=list(GRID_CONFIGS.keys()),
        index=list(GRID_CONFIGS.keys()).index(st.session_state.grid_label),
    )

with gen_col2:
    selected_diff = st.selectbox(
        "Obtížnost generátoru:",
        options=list(DIFFICULTIES.keys()),
        index=list(DIFFICULTIES.keys()).index(st.session_state.diff_label),
    )

with gen_col3:
    generate_clicked = st.button("Nové zadání", type="primary", use_container_width=True)

# Při změně rozměru, obtížnosti nebo kliknutí na tlačítko vygenerujeme novou hru
if (
    generate_clicked
    or selected_grid != st.session_state.grid_label
    or selected_diff != st.session_state.diff_label
):
    start_new_game(selected_grid, selected_diff)
    st.rerun()

clues_count = sum(1 for r in range(N) for c in range(N) if INITIAL_BOARD[r][c] != 0)
st.caption(f"Počet nápověd ve vygenerovaném zadání: **{clues_count} / {N * N}** (garantované jednoznačné řešení)")

mode_text = "REŽIM POZNÁMEK (malá čísla)" if st.session_state.notes_mode else "NORMÁLNÍ REŽIM (velká čísla)"
st.write(f"**Vyber číslo a klikni do tabulky — {mode_text}:**")

# Paleta nástrojů: čísla 1..N + guma + poznámky (📝) + lupa (🔍)
palette_cols = st.columns(N + 3, gap="small")

for num in range(1, N + 1):
    with palette_cols[num - 1]:
        st.button(
            label=str(num),
            key=f"pick_{num}",
            type="primary" if st.session_state.selected_num == num else "secondary",
            on_click=select_tool,
            args=(num,),
            disabled=(num in completed_nums),
            use_container_width=True,
        )

with palette_cols[N]:
    st.button(
        label="✕",
        key="pick_0",
        type="primary" if st.session_state.selected_num == 0 else "secondary",
        on_click=select_tool,
        args=(0,),
        disabled=all_completed,
        help="Smazat políčko nebo poznámky",
        use_container_width=True,
    )

with palette_cols[N + 1]:
    st.button(
        label="📝",
        key="pick_notes",
        type="primary" if st.session_state.notes_mode else "secondary",
        on_click=toggle_notes,
        disabled=all_completed,
        help="Zapnout/vypnout psaní malých poznámek do políček",
        use_container_width=True,
    )

with palette_cols[N + 2]:
    st.button(
        label="🔍",
        key="pick_inspect",
        type="primary" if st.session_state.selected_num == -1 else "secondary",
        on_click=select_tool,
        args=(-1,),
        help="Označit řádek a sloupec (opětovným kliknutím zrušíš zvýraznění)",
        use_container_width=True,
    )

st.caption(
    "⬜ Šedé = zadání | 🟦 Modré = vyplněné hráčem | "
    "🟪 Fialové = vybrané číslo hráče | ⬛ Tmavé = vybrané číslo zadání | "
    "🟥 Červené = chyba oproti řešení"
)

if current_mistakes:
    st.error(f"Pozor: V mřížce máš chybu ({len(current_mistakes)} políček neodpovídá řešení).")

# Vykreslení mřížky rozdělené do bloků BLOCK_R × BLOCK_C
num_block_rows = N // BLOCK_R
num_block_cols = N // BLOCK_C

for b_r in range(num_block_rows):
    block_cols = st.columns(num_block_cols, gap="small")
    for b_c in range(num_block_cols):
        with block_cols[b_c]:
            with st.container(border=True):
                for inner_r in range(BLOCK_R):
                    r = b_r * BLOCK_R + inner_r
                    cell_cols = st.columns(BLOCK_C, gap="small")
                    for inner_c in range(BLOCK_C):
                        c = b_c * BLOCK_C + inner_c
                        val = st.session_state.board[r][c]
                        if val != 0:
                            label = str(val)
                        elif st.session_state.notes[r][c]:
                            label = format_cell_notes(st.session_state.notes[r][c])
                        else:
                            label = "\u00A0"

                        with cell_cols[inner_c]:
                            st.button(
                                label=label,
                                key=f"cell_{r}_{c}",
                                on_click=cell_clicked,
                                args=(r, c),
                                use_container_width=True,
                            )

st.write("")

ctrl1, ctrl2, ctrl3 = st.columns(3)

with ctrl1:
    if st.button("Ověřit stav", use_container_width=True):
        if current_mistakes:
            st.error("Některá políčka jsou vyplněná špatně (jsou zvýrazněná červeně).")
        elif any(0 in row for row in st.session_state.board):
            st.success("Všechna dosud vyplněná čísla jsou správně!")
        else:
            st.balloons()
            st.success("Gratulace! Sudoku je kompletně vyřešené.")

with ctrl2:
    if st.button("Vyřešit", use_container_width=True):
        st.session_state.board = copy.deepcopy(st.session_state.solution)
        st.session_state.notes = [[set() for _ in range(N)] for _ in range(N)]
        st.session_state.notes_mode = False
        st.rerun()

with ctrl3:
    if st.button("Resetovat", use_container_width=True):
        st.session_state.board = copy.deepcopy(INITIAL_BOARD)
        st.session_state.notes = [[set() for _ in range(N)] for _ in range(N)]
        st.session_state.notes_mode = False
        st.session_state.active_cell = None
        st.rerun()
