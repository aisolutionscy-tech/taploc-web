import { parseSmartFragment, mapDestinations, preferredMap } from "./geo.mjs";

const greek = navigator.language.toLowerCase().startsWith("el");
document.documentElement.lang = greek ? "el" : "en";
const $ = id => document.getElementById(id);
const words = greek ? {
  opening: "Άνοιγμα τοποθεσίας",
  choosing: "Επιλέγουμε τον κατάλληλο χάρτη για τη συσκευή σου…",
  open: "Άνοιγμα στο",
  alternative: "Εναλλακτικά:",
  invalid: "Ο σύνδεσμος τοποθεσίας δεν είναι έγκυρος. Ζήτησε να σου σταλεί ξανά.",
  privacy: "Το TapLoc δεν αποθηκεύει την τοποθεσία. Ο πάροχος χάρτη λαμβάνει τις συντεταγμένες όταν ανοίξεις τον χάρτη."
} : {
  opening: "Opening shared location",
  choosing: "Choosing the best map for your phone…",
  open: "Open in",
  alternative: "Or use",
  invalid: "This location link is missing coordinates or is invalid. Ask the sender to share it again.",
  privacy: "TapLoc does not store or track this location. The selected map provider receives coordinates when you open the map."
};
const names = { apple: "Apple Maps", google: "Google Maps" };
$("heading").textContent = words.opening;
$("subtitle").textContent = words.choosing;
$("privacy").textContent = words.privacy;

const coordinates = parseSmartFragment(window.location.hash);
if (!coordinates) {
  $("heading").textContent = greek ? "Μη έγκυρος σύνδεσμος" : "Invalid location link";
  $("subtitle").textContent = "";
  $("error-message").textContent = words.invalid;
  $("error").hidden = false;
} else {
  const links = mapDestinations(coordinates.latitude, coordinates.longitude);
  const isTouchMac = /Macintosh/i.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
  const preferred = isTouchMac ? "apple" : preferredMap(navigator.userAgent);
  const other = preferred === "apple" ? "google" : "apple";
  $("preferred").href = links[preferred];
  $("preferred").textContent = `${words.open} ${names[preferred]}`;
  $("alternative").href = links[other];
  $("alternative").textContent = `${words.alternative} ${names[other]}`;
  $("choices").hidden = false;
  $("subtitle").textContent = greek
    ? `Άνοιγμα στο ${names[preferred]}… Αν δεν ανοίξει, επίλεξε τον χάρτη παρακάτω.`
    : `Opening ${names[preferred]}… If it doesn't open, choose a map below.`;

  // Best-effort automatic opening. If the browser blocks it, the two visible
  // links still work with a direct user tap. No GPS is requested from receiver.
  window.setTimeout(() => {
    if (document.visibilityState === "visible") {
      window.location.assign(links[preferred]);
    }
  }, 650);
}
