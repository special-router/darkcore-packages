async function showPackages(catalog) {
  const table = catalog.querySelector("table");
  const status = catalog.querySelector('[role="status"]');
  const feed = catalog.dataset.feed;
  const response = await fetch(`${feed}/Packages`, { cache: "no-cache" });
  if (!response.ok) throw new Error("Index unavailable");
  const index = await response.text();
  const packages = new Map();

  for (const record of index.trim().split(/\r?\n\r?\n/)) {
    const name = record.match(/^Package: ([a-z0-9-]+)\r?$/m)?.[1];
    const version = record.match(/^Version: ([0-9][0-9A-Za-z.+~-]+)\r?$/m)?.[1];
    const arch = record.match(/^Architecture: ([a-zA-Z0-9_]+)\r?$/m)?.[1];
    const file = record.match(/^Filename: (\S+)\r?$/m)?.[1];
    if (!name || !version || !arch || file !== `${name}_${version}_${arch}.ipk`) continue;
    if (!packages.has(name)) packages.set(name, []);
    packages.get(name).push({ version, file });
  }
  if (!packages.size) throw new Error("Index empty");

  for (const [name, versions] of [...packages.entries()].sort()) {
    const row = table.tBodies[0].insertRow();
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = name;
    row.append(label);

    const list = document.createElement("div");
    list.className = "versions";
    for (const { version, file } of versions) {
      const link = document.createElement("a");
      link.href = `${feed}/${encodeURIComponent(file)}`;
      link.textContent = version;
      link.setAttribute("aria-label", `Скачать ${name} ${version}`);
      list.append(link);
    }
    row.insertCell().append(list);
  }
  table.hidden = false;
  status.hidden = true;
}

for (const catalog of document.querySelectorAll("[data-feed]")) {
  showPackages(catalog).catch(() => {
    catalog.querySelector('[role="status"]').textContent =
      "Не удалось загрузить список. Откройте текстовый индекс ниже.";
  });
}
