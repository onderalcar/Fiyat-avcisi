"use strict";

const money = new Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY" });
const date = new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Istanbul" });
const $ = (id) => document.getElementById(id);
const price = (cents) => money.format(cents / 100);
const time = (stamp) => date.format(new Date(stamp));

function element(tag, value = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = value;
  node.className = className;
  return node;
}

function storeLink(product) {
  const url = new URL(product.url);
  if (url.protocol !== "https:") return element("span", "Mağaza bağlantısı yok");
  const link = element("a", "Resmî mağazada aç");
  link.href = url.href;
  return link;
}

function productRow(product, current) {
  const row = element("details", "", "row");
  const heading = element("summary");
  const title = element("span");
  title.append(element("strong", product.ad), element("small",
    [product.marka, product.sku, current ? "" : "Son taramada doğrulanamadı"].filter(Boolean).join(" · ")));
  const value = element("span", "", "price");
  value.append(element("strong", price(product.fiyat)));
  if (current && product.esik) {
    const ratio = (product.referans - product.fiyat) / product.referans;
    value.append(element("small", new Intl.NumberFormat("tr-TR", {
      style: "percent", maximumFractionDigits: 1,
    }).format(ratio) + " düşüş", "drop"));
  } else {
    value.append(element("small", "Fiyat geçmişi"));
  }
  heading.append(title, value);
  const history = element("div", "", "history");
  history.append(storeLink(product), element("p", "Karşılaştırma fiyatı " + price(product.referans)));
  const prices = element("ul");
  for (const [stamp, cents] of [...product.gecmis].reverse()) {
    prices.append(element("li", time(stamp) + " · " + price(cents)));
  }
  history.append(prices);
  row.append(heading, history);
  return row;
}

async function load() {
  const response = await fetch("veri.json", { cache: "no-store" });
  if (!response.ok) throw new Error("Veri okunamadı.");
  const data = await response.json();
  $("scan").textContent = "Son tarama · " + time(data.tarama) + " (TSİ)";
  const products = Object.values(data.urunler);
  const current = products.filter((p) => p.goruldu === data.tarama);
  for (const [value, label] of [
    [current.length, "Güncel teklif"],
    [data.kaynaklar.filter((source) => source.adet > 0).length, "Fiyat alınan marka"],
    [current.filter((p) => p.esik >= 10).length, "En az %10 düşüş"],
  ]) {
    const metric = element("div", "", "metric");
    metric.append(element("strong", value), element("span", label));
    $("summary").append(metric);
  }

  const brand = $("brand");
  for (const source of data.kaynaklar) {
    const option = element("option", source.marka);
    option.value = source.marka;
    brand.append(option);
    const card = element("div", "", "source");
    card.append(element("strong", source.marka),
      element("small", source.durum + " · " + source.adet + " teklif"));
    if (source.okunamayan) card.append(element("small", source.okunamayan + " sayfada fiyat yok"));
    $("sources").append(card);
  }

  function render() {
    const shown = products.filter((p) => !brand.value || p.marka === brand.value).sort((a, b) =>
      Number(b.goruldu === data.tarama) - Number(a.goruldu === data.tarama) ||
      b.esik - a.esik || a.ad.localeCompare(b.ad, "tr") || a.fiyat - b.fiyat);
    $("products").replaceChildren(...(shown.length
      ? shown.map((p) => productRow(p, p.goruldu === data.tarama))
      : [element("p", "Bu seçimde doğrulanmış teklif bulunamadı.", "empty")]));
  }
  brand.disabled = false;
  brand.addEventListener("change", render);
  render();

  for (const deal of data.indirimler) {
    const row = element("div", "", "row");
    row.append(element("strong", [deal.marka, deal.ad, deal.sku].filter(Boolean).join(" · ")),
      element("p", price(deal.fiyat) + " · önceki referans " + price(deal.referans)),
      element("p", time(deal.tarih)), storeLink(deal));
    $("deals").append(row);
  }
  if (!data.indirimler.length) {
    $("deals").append(element("p", "Henüz %10 veya üzeri doğrulanmış düşüş görülmedi.", "empty"));
  }
}

load().catch(() => { $("scan").textContent = "Tarama verisi yüklenemedi."; });
