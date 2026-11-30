// 테마 버튼을 누르면 밝은 화면과 어두운 화면이 바뀝니다.
const themeButton = document.querySelector(".theme-toggle");
const themeIcon = document.querySelector(".theme-icon");

themeButton.addEventListener("click", () => {
  const isDark = document.body.classList.toggle("dark-mode");
  themeButton.setAttribute("aria-pressed", String(isDark));
  themeButton.setAttribute("aria-label", isDark ? "밝은 모드로 전환" : "다크 모드로 전환");
  themeIcon.textContent = isDark ? "☀" : "☾";
});
