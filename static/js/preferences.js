const themeSelect = document.getElementById("display-theme");
const animationsToggle = document.getElementById("animations-enabled");
const savedTheme = localStorage.getItem("tictactoe-theme");
const savedAnimations = localStorage.getItem("tictactoe-animations");
const themes = ["light", "dark", "neon", "classic"];

if (savedTheme && themes.includes(savedTheme)) {
  document.body.dataset.theme = savedTheme;
}

if (themeSelect) {
  themeSelect.value = document.body.dataset.theme || "dark";
  themeSelect.addEventListener("change", () => {
    document.body.dataset.theme = themeSelect.value;
    localStorage.setItem("tictactoe-theme", themeSelect.value);
  });
}

if (animationsToggle) {
  animationsToggle.checked = savedAnimations !== "off";
  document.body.dataset.motion = animationsToggle.checked ? "on" : "off";
  animationsToggle.addEventListener("change", () => {
    document.body.dataset.motion = animationsToggle.checked ? "on" : "off";
    localStorage.setItem(
      "tictactoe-animations",
      animationsToggle.checked ? "on" : "off",
    );
  });
}

const winnerBanner = document.querySelector("[data-completed-game-id]");
const prefersReducedMotion = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
).matches;

if (
  winnerBanner &&
  animationsToggle?.checked &&
  !prefersReducedMotion &&
  sessionStorage.getItem("tictactoe-last-celebrated-game") !==
    winnerBanner.dataset.completedGameId
) {
  sessionStorage.setItem(
    "tictactoe-last-celebrated-game",
    winnerBanner.dataset.completedGameId,
  );
  const confettiLayer = document.querySelector(".confetti-layer");
  const colors = ["#f87171", "#facc15", "#4ade80", "#60a5fa", "#c084fc"];

  for (let index = 0; index < 120; index += 1) {
    const piece = document.createElement("span");
    piece.className = "confetti-piece";
    const fromLeft = index % 2 === 0;
    const direction = fromLeft ? 1 : -1;
    const burstDistance = 20 + Math.random() * 55;
    const drift = Math.random() * 24 - 12;
    if (fromLeft) {
      piece.style.left = "0";
    } else {
      piece.style.right = "0";
    }
    piece.style.top = `${10 + Math.random() * 75}%`;
    piece.style.backgroundColor = colors[index % colors.length];
    piece.style.setProperty("--confetti-start-x", `${direction * -6}vw`);
    piece.style.setProperty("--confetti-burst-x", `${direction * burstDistance}vw`);
    piece.style.setProperty(
      "--confetti-end-x",
      `${direction * burstDistance + drift}vw`,
    );
    piece.style.setProperty("--confetti-duration", `${1.8 + Math.random() * 1.4}s`);
    piece.style.animationDelay = `${Math.random() * 0.8}s`;
    piece.addEventListener("animationend", () => piece.remove(), { once: true });
    confettiLayer.append(piece);
  }
}
