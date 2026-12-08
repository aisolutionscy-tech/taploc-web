import { inspectPosition, shareMapMessage } from "./geo.mjs";

const strings = {
  en: {
    heading: "Your location.<br>One simple share.",
    intro: "Find your location, then choose who to send it to.",
    share: "Choose who to send to",
    locate: "Find my location",
    locating: "Finding your location…",
    copy: "Copy all three map links",
    privacy: "No account. No tracking. No TapLoc servers. Only you decide when to share.",
    installTitle: "Add TapLoc to your Home Screen",
    installText: "In Safari, tap Share → Add to Home Screen → Add. Then tap the TapLoc icon when you want to send your location.",
    ready: "Ready to find your location",
    initialDetail: "Your position stays on this device until you choose to share.",
    loading: "Finding your current location…",
    precise: "Location is ready to share",
    precision: n => `Accuracy: approximately ${Math.round(n)} meters. Choose a person to share with.`,
    noGPS: "Location is not available in this browser.",
    insecure: "Location needs a secure HTTPS website.",
    stale: "Location was too old. Tap Find my location again.",
    inaccurate: "GPS is not precise enough. Try again outside or near a window.",
    error: "Could not get your location. Check your location settings and try again.",
    denied: "Allow TapLoc to access Location in iPhone Settings, then try again.",
    timeout: "GPS did not respond. Try again.",
    shared: "Share menu closed. The selected messaging app controls delivery.",
    cancelled: "Sharing cancelled. Nothing was sent by TapLoc.",
    copied: "All three map links copied.",
    failedCopy: "Copy was unavailable. Use the share button.",
    expired: "Location has expired. Find a new location before sharing.",
    shareFailed: "Could not open sharing. Try again or copy the map link.",
    shareText: "Here is my current location:"
  },
  el: {
    heading: "Η τοποθεσία σου.<br>Με μία κίνηση.",
    intro: "Βρες την τοποθεσία σου και διάλεξε σε ποιον θα τη στείλεις.",
    share: "Διάλεξε παραλήπτη",
    locate: "Βρες την τοποθεσία μου",
    locating: "Εντοπισμός τοποθεσίας…",
    copy: "Αντιγραφή και των 3 συνδέσμων",
    privacy: "Χωρίς λογαριασμό, παρακολούθηση ή διακομιστές TapLoc. Εσύ επιλέγεις πότε θα στείλεις την τοποθεσία.",
    installTitle: "Πρόσθεσε το TapLoc στην αρχική οθόνη",
    installText: "Στο Safari πάτησε Κοινοποίηση → Προσθήκη στην οθόνη Αφετηρίας → Προσθήκη. Μετά πάτησε το εικονίδιο TapLoc.",
    ready: "Έτοιμο για εντοπισμό",
    initialDetail: "Η τοποθεσία μένει στη συσκευή μέχρι να επιλέξεις κοινοποίηση.",
    loading: "Γίνεται εντοπισμός τοποθεσίας…",
    precise: "Η τοποθεσία είναι έτοιμη",
    precision: n => `Ακρίβεια περίπου ${Math.round(n)} μέτρα. Διάλεξε σε ποιον θα τη στείλεις.`,
    noGPS: "Η τοποθεσία δεν είναι διαθέσιμη στον περιηγητή.",
    insecure: "Η τοποθεσία απαιτεί ασφαλή ιστοσελίδα HTTPS.",
    stale: "Η τοποθεσία είναι παλιά. Πάτησε ξανά για νέο εντοπισμό.",
    inaccurate: "Η τοποθεσία δεν είναι αρκετά ακριβής. Δοκίμασε σε εξωτερικό χώρο.",
    error: "Αδυναμία εντοπισμού. Έλεγξε τις ρυθμίσεις τοποθεσίας.",
    denied: "Δώσε άδεια τοποθεσίας στο TapLoc από τις Ρυθμίσεις και ξαναδοκίμασε.",
    timeout: "Ο εντοπισμός άργησε πολύ. Δοκίμασε ξανά.",
    shared: "Το μενού κοινοποίησης έκλεισε. Η αποστολή εξαρτάται από την εφαρμογή μηνυμάτων.",
    cancelled: "Η κοινοποίηση ακυρώθηκε. Το TapLoc δεν έστειλε τίποτα.",
    copied: "Αντιγράφηκαν και οι 3 σύνδεσμοι.",
    failedCopy: "Η αντιγραφή απέτυχε. Δοκίμασε την κοινοποίηση.",
    expired: "Η τοποθεσία έληξε. Βρες νέα τοποθεσία πριν την κοινοποίηση.",
    shareFailed: "Δεν άνοιξε η κοινοποίηση. Δοκίμασε ξανά ή αντέγραψε τον σύνδεσμο.",
    shareText: "Εδώ είναι η τοποθεσία μου:"
  }
};
const language = navigator.language.toLowerCase().startsWith("el") ? "el" : "en";
const t = strings[language];
document.documentElement.lang = language;
const byId = id => document.getElementById(id);
const locateButton = byId("locate");
const shareButton = byId("share");
const copyButton = byId("copy");
const statusText = byId("status");
const detail = byId("details");
const dot = byId("status-dot");
let lastPosition = null;
let mapURL = null;
let locating = false;

for (const node of document.querySelectorAll("[data-i18n]")) {
  const key = node.dataset.i18n;
  if (key === "heading") node.innerHTML = t.heading; // Fixed local strings, not external content
  else if (typeof t[key] === "string") node.textContent = t[key];
}
statusText.textContent = t.ready;
detail.textContent = t.initialDetail;

function setStatus(label, description, kind = "") {
  statusText.textContent = label;
  detail.textContent = description;
  dot.className = "dot" + (kind ? " " + kind : "");
}
function invalidate(label = t.ready, description = t.initialDetail, kind = "") {
  lastPosition = null;
  mapURL = null;
  shareButton.disabled = true;
  copyButton.disabled = true;
  setStatus(label, description, kind);
}
function locate() {
  if (locating) return;
  if (!window.isSecureContext) {
    invalidate(t.insecure, t.initialDetail, "error");
    return;
  }
  if (!navigator.geolocation) {
    invalidate(t.noGPS, t.initialDetail, "error");
    return;
  }
  locating = true;
  invalidate(t.loading, t.locating, "busy");
  locateButton.disabled = true;
  locateButton.querySelector("[data-i18n]").textContent = t.locating;

  navigator.geolocation.getCurrentPosition(
    position => {
      locating = false;
      locateButton.disabled = false;
      locateButton.querySelector("[data-i18n]").textContent = t.locate;
      const inspected = inspectPosition(position);
      if (!inspected.ok) {
        const label = inspected.reason === "inaccurate" ? t.inaccurate :
                      inspected.reason === "stale" ? t.stale : t.error;
        invalidate(label, t.initialDetail, "error");
        return;
      }
      lastPosition = position;
      mapURL = shareMapMessage(inspected.latitude, inspected.longitude, t.shareText);
      shareButton.disabled = false;
      copyButton.disabled = false;
      setStatus(t.precise, t.precision(inspected.accuracy), "ready");
    },
    error => {
      locating = false;
      locateButton.disabled = false;
      locateButton.querySelector("[data-i18n]").textContent = t.locate;
      invalidate(error.code === 1 ? t.denied : error.code === 3 ? t.timeout : t.error,
        t.initialDetail, "error");
    },
    {enableHighAccuracy: true, maximumAge: 5_000, timeout: 16_000}
  );
}
function freshLink() {
  if (!mapURL || !lastPosition) return null;
  if (!inspectPosition(lastPosition).ok) {
    invalidate(t.expired, t.initialDetail, "error");
    return null;
  }
  return mapURL;
}
locateButton.addEventListener("click", locate);
shareButton.addEventListener("click", async () => {
  const url = freshLink();
  if (!url) return;
  if (navigator.share) {
    try {
      // iOS requires a fresh user gesture; this call happens DIRECTLY inside a button press.
      await navigator.share({text: url});
      setStatus(t.precise, t.shared, "ready");
    } catch (error) {
      if (error?.name === "AbortError") setStatus(t.precise, t.cancelled, "ready");
      else setStatus(t.shareFailed, t.initialDetail, "error");
    }
  } else {
    await copyURL(url);
  }
});
async function copyURL(url) {
  try {
    await navigator.clipboard.writeText(url);
    setStatus(t.precise, t.copied, "ready");
  } catch {
    setStatus(t.failedCopy, t.initialDetail, "error");
  }
}
copyButton.addEventListener("click", () => {
  const url = freshLink();
  if (url) void copyURL(url);
});
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && lastPosition && !inspectPosition(lastPosition).ok) {
    invalidate(t.expired, t.initialDetail);
  }
});
if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("./sw.js").catch(() => {});
}
if (window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true) {
  // Opening the single-purpose Home Screen app is itself the user's location request.
  // Never poll GPS in the background or send it to a server.
  locate();
}
