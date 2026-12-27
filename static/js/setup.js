// Zeigt je nach Spielfeldgröße nur erlaubte Gewinnlängen an.
const allowedWinLengths = {
  3: [3],
  4: [4],
  5: [4, 5],
  6: [4, 5, 6],
};

document.querySelectorAll("[data-board-size]").forEach((sizeSelect) => {
  const winSelect = document.getElementById(sizeSelect.dataset.winTarget);
  if (!winSelect) {
    return;
  }

  const updateWinLengths = () => {
    const lengths = allowedWinLengths[sizeSelect.value];
    winSelect.replaceChildren(
      ...lengths.map((length) => {
        const option = document.createElement("option");
        option.value = length;
        option.textContent = `${length} in einer Reihe`;
        return option;
      }),
    );
  };

  sizeSelect.addEventListener("change", updateWinLengths);
  updateWinLengths();
});

document.querySelectorAll(".mode-panel").forEach((form) => {
  const symbolSelects = [...form.querySelectorAll("[data-player-symbol]")];

  symbolSelects.forEach((select, index) => {
    select.addEventListener("change", () => {
      const otherSelect = symbolSelects[1 - index];
      if (otherSelect && otherSelect.value === select.value) {
        otherSelect.value = [...otherSelect.options]
          .map((option) => option.value)
          .find((value) => value !== select.value);
      }
    });
  });
});
