// Zeigt je nach Spielfeldgröße nur erlaubte Gewinnlängen an.
const allowedWinLengths = {
  3: [3],
  4: [4],
  5: [4, 5],
  6: [4, 5, 6],
};

const modeSelect = document.getElementById("game-mode");
const modePanels = [...document.querySelectorAll("[data-mode-panel]")];
const savedMode = localStorage.getItem("tictactoe-game-mode");

if (modeSelect) {
  if ([...modeSelect.options].some((option) => option.value === savedMode)) {
    modeSelect.value = savedMode;
  }

  const updateModePanels = () => {
    modePanels.forEach((panel) => {
      panel.hidden = panel.dataset.modePanel !== modeSelect.value;
    });
  };

  modeSelect.addEventListener("change", () => {
    localStorage.setItem("tictactoe-game-mode", modeSelect.value);
    updateModePanels();
  });
  updateModePanels();
}

document.querySelectorAll(".mode-panel").forEach((form) => {
  const preferenceKey = form.dataset.preferenceKey;
  const controls = [...form.querySelectorAll("input[name], select[name]")];
  const sizeSelect = form.querySelector("[data-board-size]");
  const winSelect = sizeSelect
    ? document.getElementById(sizeSelect.dataset.winTarget)
    : null;

  controls.forEach((control) => {
    if (control.matches("[data-win-length]")) {
      return;
    }
    const savedValue = localStorage.getItem(`${preferenceKey}:${control.name}`);
    if (savedValue === null) {
      return;
    }
    if (
      control instanceof HTMLSelectElement &&
      ![...control.options].some((option) => option.value === savedValue)
    ) {
      return;
    }
    if (
      control instanceof HTMLInputElement &&
      control.maxLength >= 0 &&
      savedValue.length > control.maxLength
    ) {
      return;
    }
    control.value = savedValue;
  });

  if (sizeSelect && winSelect) {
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
      const savedWinLength = localStorage.getItem(
        `${preferenceKey}:win_length`,
      );
      if (lengths.some((length) => String(length) === savedWinLength)) {
        winSelect.value = savedWinLength;
      }
    };

    sizeSelect.addEventListener("change", updateWinLengths);
    updateWinLengths();
  }

  const savedWinLength = localStorage.getItem(`${preferenceKey}:win_length`);
  if (
    winSelect &&
    [...winSelect.options].some((option) => option.value === savedWinLength)
  ) {
    winSelect.value = savedWinLength;
  }

  const savePreferences = () => {
    controls.forEach((control) => {
      localStorage.setItem(`${preferenceKey}:${control.name}`, control.value);
    });
  };
  form.addEventListener("input", savePreferences);
  form.addEventListener("change", savePreferences);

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
