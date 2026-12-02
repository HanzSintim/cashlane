// Every string the customer screen shows, in French and English.
// French is the default (shops in France); each new customer starts in French.
export const DEFAULT_LANG = "fr";

const T = {
  fr: {
    switchTo: "English",
    basket: "Votre panier",
    total: "Total",
    scanTitle: "Scanner un article",
    scanPlaceholder: "Scannez un code-barres ou un code de bon",
    noBarcode: "Articles sans code-barres",
    each: "l'unité",
    voucher: "Bon",
    emptyBasket: "Scannez votre premier article pour commencer.",
    finishVoucher: "Terminer (payé par bon)",
    payCash: "Payer en espèces",
    payCard: "Payer par carte",
    clearBasket: "Vider le panier",
    leftToPay: "Reste à payer",
    cashIn: "Espèces insérées",
    canTake: "La caisse accepte en ce moment",
    hintOk: "Insérez des billets ou des pièces. La monnaie est rendue automatiquement.",
    hintFault: "Le rendu de monnaie est en panne : la caisse n'accepte que le montant restant à payer.",
    hintLow: "Les pièces et billets grisés demanderaient plus de monnaie que la caisse n'en contient : elle les rendrait.",
    notTaken: "Refusés pour le moment : ",
    restCard: "Payer le reste par carte",
    cardInstead: "Payer plutôt par carte",
    cancelRefund: "Annuler et rembourser ",
    backBasket: "Retour au panier",
    cardTitle: "Suivez les instructions du terminal",
    cardSub: (a) => `Paiement de ${a} par carte.`,
    returning: "Remboursement en cours",
    paying: "Rendu de la monnaie",
    comingOut: (a) => `${a} sortent en dessous.`,
    cancelled: "Paiement annulé",
    thanks: "Merci !",
    takeChange: "Prenez votre monnaie : ",
    takeMoney: "Reprenez votre argent : ",
    voucherWhy: (a) => `La caisse n'a pas pu rendre ${a} en espèces. Ce bon figure sur votre ticket.`,
    voucherUse: "Scannez-le à n'importe quelle caisse ou présentez-le à l'accueil.",
    cash: "Espèces",
    card: "Carte",
    refund: "Remboursement",
    change: "Monnaie",
    newShop: "Nouvelle course",
    resets: "Cet écran se réinitialise dans quelques secondes.",
  },
  en: {
    switchTo: "Français",
    basket: "Your basket",
    total: "Total",
    scanTitle: "Scan an item",
    scanPlaceholder: "Scan a barcode or a voucher code",
    noBarcode: "Items without a barcode",
    each: "each",
    voucher: "Voucher",
    emptyBasket: "Scan your first item to start.",
    finishVoucher: "Finish (paid by voucher)",
    payCash: "Pay with cash",
    payCard: "Pay with card",
    clearBasket: "Clear basket",
    leftToPay: "Left to pay",
    cashIn: "Cash in",
    canTake: "The machine can take right now",
    hintOk: "Insert notes or coins. Change comes out automatically.",
    hintFault: "Change is out of order, so the machine only takes money up to what is left to pay.",
    hintLow: "Greyed out pieces would need more change than the machine holds, so it will hand them back.",
    notTaken: "Not taken now: ",
    restCard: "Pay the rest by card",
    cardInstead: "Pay by card instead",
    cancelRefund: "Cancel and refund ",
    backBasket: "Back to basket",
    cardTitle: "Follow the card reader",
    cardSub: (a) => `Paying ${a} by card.`,
    returning: "Returning your money",
    paying: "Paying your change",
    comingOut: (a) => `${a} is coming out below.`,
    cancelled: "Payment cancelled",
    thanks: "Thank you!",
    takeChange: "Take your change: ",
    takeMoney: "Take your money: ",
    voucherWhy: (a) => `The machine could not pay ${a} in cash. This voucher is on your receipt.`,
    voucherUse: "Scan it at any lane, or show it at the service desk.",
    cash: "Cash",
    card: "Card",
    refund: "Refund",
    change: "Change",
    newShop: "Start a new shop",
    resets: "This screen resets in a few seconds.",
  },
};

let lang = DEFAULT_LANG;
export const getLang = () => lang;
export const setLang = (l) => (lang = T[l] ? l : DEFAULT_LANG);

export function t(key, ...args) {
  const v = T[lang][key] ?? T.en[key] ?? key;
  return typeof v === "function" ? v(...args) : v;
}

// Pick the right language from objects the server sends in both.
export const pick = (en, fr) => (lang === "fr" && fr ? fr : en);
