const API_BASE_URL = "http://54.180.123.65:8000";
const DOWNLOAD_URL = `${API_BASE_URL}/resumes/template/download`;

const stateLoading = document.getElementById("state-loading");
const stateError = document.getElementById("state-error");
const stateSuccess = document.getElementById("state-success");
const btnDownload = document.getElementById("btn-download");
const btnCopy = document.getElementById("btn-copy");
const copyLabel = document.getElementById("copy-label");
const downloadBtn = document.getElementById("btn-download");
const copyBtn = document.getElementById("btn-copy");

function showState(name) {
  [stateLoading, stateError, stateSuccess].forEach((el) => {
    if (el) el.classList.add("hidden");
  });

  if (name === "loading" && stateLoading) stateLoading.classList.remove("hidden");
  if (name === "error" && stateError) stateError.classList.remove("hidden");
  if (name === "success" && stateSuccess) stateSuccess.classList.remove("hidden");
}

async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const input = document.createElement("input");
      input.value = text;
      input.setAttribute("readonly", "");
      input.style.position = "fixed";
      input.style.opacity = "0";
      input.style.pointerEvents = "none";
      document.body.appendChild(input);
      input.select();
      input.setSelectionRange(0, text.length);
      const success = document.execCommand("copy");
      document.body.removeChild(input);
      return success;
    } catch {
      return false;
    }
  }
}
// ✅ 다운로드 버튼
downloadBtn.addEventListener("click", async () => {
  downloadBtn.classList.add("loading");
  downloadBtn.disabled = true;

  try {
    const link = document.createElement("a");
    link.href = DOWNLOAD_URL; 
    link.download = "";
    document.body.appendChild(link);
    link.click();
    link.remove();
    //로딩 유지
    await new Promise((res) => setTimeout(res, 800));

    //다운로드 성공 상태
    downloadBtn.classList.remove("loading");
    downloadBtn.classList.add("success");

    //3초후 복귀 
    setTimeout(() => {
        downloadBtn.classList.remove("success");
        downloadBtn.disabled = false;
    }, 3000);
  } catch (e) {
    alert("다운로드 중 오류가 발생했습니다.");
    downloadBtn.classList.remove("loading");
    downloadBtn.disabled = false;
  }
});


// 복사 버튼
copyBtn.addEventListener("click", async () => {
  const success = await copyToClipboard(window.location.href);

  copyLabel.textContent = success ? "복사됨!" : "복사 실패";
  copyBtn.disabled = true;

  setTimeout(() => {
    copyLabel.textContent = "URL 복사";
    copyBtn.disabled = false;
  }, 1500);
});


(function initThemeToggle() {
  const toggle = document.querySelector("[data-theme-toggle]");
  const root = document.documentElement;
  let theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

  const sunIcon = `
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <circle cx="12" cy="12" r="5"></circle>
      <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"></path>
    </svg>
  `;

  const moonIcon = `
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
    </svg>
  `;

  function applyTheme(nextTheme) {
    root.setAttribute("data-theme", nextTheme);
    if (toggle) {
      toggle.innerHTML = nextTheme === "dark" ? sunIcon : moonIcon;
      toggle.setAttribute("aria-label", nextTheme === "dark" ? "라이트 모드로 전환" : "다크 모드로 전환");
    }
  }

  applyTheme(theme);

  toggle?.addEventListener("click", () => {
    theme = theme === "dark" ? "light" : "dark";
    applyTheme(theme);
  });
})();

function init() {
  showState("loading");

  setTimeout(() => {
    showState("success");
  }, 400);
}

init();