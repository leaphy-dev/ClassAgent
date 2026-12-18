document.querySelectorAll("[data-member-search]").forEach((input) => {
    const list = document.getElementById(input.dataset.target);
    if (!list) {
        return;
    }

    const rows = Array.from(list.querySelectorAll("[data-member-row]"));
    const empty = list.querySelector("[data-member-search-empty]");

    const applyFilter = () => {
        const query = input.value.trim().toLowerCase();
        let visible = 0;

        rows.forEach((row) => {
            const text = (row.dataset.search || "").toLowerCase();
            const match = !query || text.includes(query);
            row.hidden = !match;
            if (match) {
                visible += 1;
            }
        });

        if (empty) {
            empty.hidden = !query || visible > 0 || rows.length === 0;
        }
    };

    input.addEventListener("input", applyFilter);
});
