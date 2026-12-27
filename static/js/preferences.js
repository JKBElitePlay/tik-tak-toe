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

  for (let index = 0; index < 36; index += 1) {
    const piece = document.createElement("span");
    piece.className = "confetti-piece";
    piece.style.left = `${Math.random() * 100}%`;
    piece.style.backgroundColor = colors[index % colors.length];
    piece.style.setProperty("--confetti-drift", `${Math.random() * 30 - 15}vw`);
    piece.style.setProperty("--confetti-duration", `${2 + Math.random()}s`);
    piece.style.animationDelay = `${Math.random() * 0.6}s`;
    piece.addEventListener("animationend", () => piece.remove(), { once: true });
    confettiLayer.append(piece);
  }
}
