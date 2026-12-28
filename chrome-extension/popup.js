const textEl = document.getElementById("text");
const msgEl = document.getElementById("msg");

chrome.storage.local.get(["mc_text"], (data) => {
  if (data.mc_text) textEl.value = data.mc_text;
});
textEl.addEventListener("input", () => {
  chrome.storage.local.set({ mc_text: textEl.value });
});

document.getElementById("copy").onclick = async () => {
  await navigator.clipboard.writeText(textEl.value);
  msgEl.textContent = "Đã sao chép. Anh dán vào ô nhập bằng Ctrl+V.";
};

document.getElementById("fill").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id) { msgEl.textContent = "Không tìm thấy tab đang mở."; return; }
  try {
    const [result] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (value) => {
        const el = document.activeElement;
        if (!el) return false;
        if (el.isContentEditable) {
          document.execCommand("selectAll", false, null);
          return document.execCommand("insertText", false, value);
        }
        if ("value" in el) {
          el.focus();
          el.value = value;
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          return true;
        }
        return false;
      },
      args: [textEl.value],
    });
    msgEl.textContent = result && result.result
      ? "Đã điền. Anh kiểm tra lại rồi tự bấm đăng nhé."
      : "Chưa điền được: anh bấm chuột vào ô nhập trên trang trước, rồi thử lại.";
  } catch (e) {
    msgEl.textContent = "Trang này không cho extension điền. Anh dùng nút Sao chép rồi Ctrl+V.";
  }
};
