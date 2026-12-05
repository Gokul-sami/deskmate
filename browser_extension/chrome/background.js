const api = globalThis.browser || chrome;
let port = null;

function connect() {
  try {
    port = api.runtime.connectNative("com.deskmate.browser");
    port.onMessage.addListener(handleMessage);
    port.onDisconnect.addListener(() => { port = null; setTimeout(connect, 3000); });
  } catch (error) { port = null; setTimeout(connect, 3000); }
}

function handleMessage(message) {
  for (const command of message.commands || []) {
    if (command.type === "redirect") {
      api.tabs.update(command.tabId, {url: command.url});
    } else if (command.type === "warning") {
      api.notifications.create({type: "basic", iconUrl: "icon.png",
        title: command.title, message: command.message});
    }
  }
}

async function sendActiveTab() {
  if (!port) return;
  try {
    const tabs = await api.tabs.query({active: true, lastFocusedWindow: true});
    const tab = tabs[0];
    if (!tab || !tab.id) return;
    let domain = "";
    try { domain = new URL(tab.url || "").hostname.toLowerCase(); } catch (error) {}
    port.postMessage({type: "active", browser: browserName(), tabId: tab.id,
      windowId: tab.windowId, title: tab.title || "Untitled", url: tab.url || "", domain: domain});
  } catch (error) {}
}

function browserName() {
  const agent = navigator.userAgent;
  if (agent.includes("Firefox")) return "firefox.exe";
  if (agent.includes("Edg")) return "msedge.exe";
  if (agent.includes("OPR")) return "opera.exe";
  return "chrome.exe";
}

api.tabs.onActivated.addListener(sendActiveTab);
api.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.url || changeInfo.title || changeInfo.status === "complete") sendActiveTab();
});
api.windows.onFocusChanged.addListener(sendActiveTab);
api.runtime.onStartup.addListener(sendActiveTab);
setInterval(sendActiveTab, 2000);
connect();
sendActiveTab();
