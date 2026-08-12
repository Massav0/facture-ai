/**
 * FactureIA — JavaScript vanilla.
 * Gère la navigation mobile, le formulaire de création, l'appel à
 * /api/extract-lines, le tableau de lignes éditable avec calcul des
 * totaux en direct, et l'appel à /api/generate-pdf pour le téléchargement.
 */

(function () {
  "use strict";

  const STORAGE_KEY = "factureData";
  const MIN_DESCRIPTION_LENGTH = 15;

  document.addEventListener("DOMContentLoaded", () => {
    if (window.lucide) window.lucide.createIcons();
    initMobileNav();
    initCreateForm();
    initReviewPage();
  });

  // -----------------------------------------------------------------------
  function initMobileNav() {
    const toggle = document.getElementById("navToggle");
    const mobileNav = document.getElementById("mobileNav");
    if (!toggle || !mobileNav) return;

    toggle.addEventListener("click", () => {
      const isOpen = mobileNav.classList.toggle("is-open");
      toggle.classList.toggle("is-open", isOpen);
      toggle.setAttribute("aria-expanded", String(isOpen));
    });

    mobileNav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        mobileNav.classList.remove("is-open");
        toggle.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // -----------------------------------------------------------------------
  // Page /create
  // -----------------------------------------------------------------------
  function initCreateForm() {
    const form = document.getElementById("createForm");
    if (!form) return;

    const description = document.getElementById("description");
    const counter = document.getElementById("charCounter");
    const submitBtn = document.getElementById("submitBtn");
    const errorBox = document.getElementById("formError");
    const errorText = document.getElementById("formErrorText");
    const overlay = document.getElementById("loadingOverlay");
    const stepItems = overlay ? Array.from(overlay.querySelectorAll(".loading-steps li")) : [];

    let stepTimer = null;

    function updateCounter() {
      const length = description.value.length;
      counter.textContent = length === 1 ? "1 caractère" : `${length} caractères`;
    }
    description.addEventListener("input", updateCounter);
    updateCounter();

    function showError(message) {
      errorText.textContent = message;
      errorBox.hidden = false;
      if (window.lucide) window.lucide.createIcons();
    }
    function hideError() { errorBox.hidden = true; }

    function startLoadingAnimation() {
      overlay.hidden = false;
      document.body.style.overflow = "hidden";
      if (window.lucide) window.lucide.createIcons();

      let current = 0;
      stepItems.forEach((li) => li.classList.remove("is-active", "is-done"));
      if (stepItems[0]) stepItems[0].classList.add("is-active");

      stepTimer = window.setInterval(() => {
        if (current >= stepItems.length - 1) {
          window.clearInterval(stepTimer);
          return;
        }
        stepItems[current].classList.remove("is-active");
        stepItems[current].classList.add("is-done");
        current += 1;
        stepItems[current].classList.add("is-active");
      }, 1100);
    }

    function stopLoadingAnimation() {
      if (stepTimer) window.clearInterval(stepTimer);
      overlay.hidden = true;
      document.body.style.overflow = "";
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      hideError();

      const desc = description.value.trim();
      const emNom = document.getElementById("emNom").value.trim();
      const clNom = document.getElementById("clNom").value.trim();
      const numFacture = document.getElementById("numFacture").value.trim();

      if (!emNom) { showError("Le nom de l'émetteur est obligatoire."); return; }
      if (!clNom) { showError("Le nom du client est obligatoire."); return; }
      if (!numFacture) { showError("Le numéro de facture est obligatoire."); return; }
      if (!desc) { showError("Veuillez décrire la prestation avant de lancer la génération."); return; }
      if (desc.length < MIN_DESCRIPTION_LENGTH) {
        showError("La description est trop courte pour être analysée correctement.");
        return;
      }

      const formData = {
        emetteur: {
          nom: emNom,
          siret: document.getElementById("emSiret").value.trim(),
          adresse: document.getElementById("emAdresse").value.trim(),
        },
        client: {
          nom: clNom,
          adresse: document.getElementById("clAdresse").value.trim(),
        },
        numero_facture: numFacture,
        date_facture: document.getElementById("dateFacture").value,
        date_prestation: document.getElementById("datePrestation").value,
        conditions_paiement: document.getElementById("conditionsPaiement").value.trim(),
        description: desc,
      };

      submitBtn.disabled = true;
      startLoadingAnimation();

      try {
        const response = await fetch("/api/extract-lines", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ description: desc }),
        });

        let body;
        try { body = await response.json(); } catch (_e) { throw new Error("invalid_json"); }
        if (!response.ok) throw new Error(body && body.message ? body.message : "server_error");

        const payload = {
          form: formData,
          extraction: body.data,
        };
        window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
        window.location.href = "/review";
      } catch (err) {
        stopLoadingAnimation();
        submitBtn.disabled = false;
        const message =
          err && err.message && err.message !== "invalid_json" && err.message !== "server_error"
            ? err.message
            : "Une erreur est survenue. Veuillez réessayer dans quelques instants.";
        showError(message);
      }
    });
  }

  // -----------------------------------------------------------------------
  // Page /review
  // -----------------------------------------------------------------------
  function initReviewPage() {
    const root = document.getElementById("reviewRoot");
    const empty = document.getElementById("reviewEmpty");
    if (!root || !empty) return;

    let stored = null;
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      stored = raw ? JSON.parse(raw) : null;
    } catch (_e) { stored = null; }

    if (!stored || !stored.form) {
      empty.hidden = false;
      if (window.lucide) window.lucide.createIcons();
      return;
    }

    root.hidden = false;
    setupReview(stored);
    if (window.lucide) window.lucide.createIcons();
  }

  function setupReview(stored) {
    const form = stored.form;
    const extraction = stored.extraction || {};

    document.getElementById("revEmetteur").textContent =
      [form.emetteur.nom, form.emetteur.adresse].filter(Boolean).join("\n");
    document.getElementById("revClient").textContent =
      [form.client.nom, form.client.adresse].filter(Boolean).join("\n");
    document.getElementById("revNumero").textContent =
      form.numero_facture + (form.date_facture ? ` · ${form.date_facture}` : "");

    const noteBox = document.getElementById("aiNote");
    const noteText = document.getElementById("aiNoteText");
    if (extraction.notes) {
      noteText.textContent = extraction.notes;
      noteBox.hidden = false;
    }

    const tvaInput = document.getElementById("tvaInput");
    const remiseInput = document.getElementById("remiseInput");
    const tvaHint = document.getElementById("tvaHint");

    if (extraction.taux_tva_detecte !== null && extraction.taux_tva_detecte !== undefined) {
      tvaInput.value = extraction.taux_tva_detecte;
      tvaHint.textContent = "Taux détecté automatiquement — modifiable.";
    } else {
      tvaHint.textContent = "Aucun taux détecté — laissez à 0 si non applicable.";
    }
    if (extraction.remise_globale_pourcentage) {
      remiseInput.value = extraction.remise_globale_pourcentage;
    }

    const tbody = document.getElementById("linesTableBody");

    function addRow(line) {
      line = line || { designation: "", quantite: 1, unite: "", prix_unitaire: 0 };
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="col-desc"><input type="text" class="ln-desc" value="${escapeAttr(line.designation)}" placeholder="Désignation"></td>
        <td class="col-qty"><input type="number" class="ln-qty" value="${line.quantite}" min="0" step="0.01"></td>
        <td class="col-unit"><input type="text" class="ln-unit" value="${escapeAttr(line.unite || "")}" placeholder="unité"></td>
        <td class="col-price"><input type="number" class="ln-price" value="${line.prix_unitaire}" min="0" step="0.01"></td>
        <td class="col-amount ln-amount">0,00 €</td>
        <td class="col-actions">
          <button type="button" class="remove-line-btn" aria-label="Supprimer la ligne"><i data-lucide="trash-2"></i></button>
        </td>
      `;
      tbody.appendChild(tr);

      tr.querySelectorAll("input").forEach((input) => input.addEventListener("input", recalculate));
      tr.querySelector(".remove-line-btn").addEventListener("click", () => {
        tr.remove();
        recalculate();
      });

      if (window.lucide) window.lucide.createIcons();
    }

    const lines = (extraction.lignes && extraction.lignes.length) ? extraction.lignes : [null];
    lines.forEach(addRow);

    document.getElementById("addLineBtn").addEventListener("click", () => {
      addRow();
      recalculate();
    });

    tvaInput.addEventListener("input", recalculate);
    remiseInput.addEventListener("input", recalculate);

    function currentLines() {
      return Array.from(tbody.querySelectorAll("tr")).map((tr) => {
        const designation = tr.querySelector(".ln-desc").value.trim();
        const quantite = parseFloat(tr.querySelector(".ln-qty").value) || 0;
        const unite = tr.querySelector(".ln-unit").value.trim();
        const prix_unitaire = parseFloat(tr.querySelector(".ln-price").value) || 0;
        const montant = quantite * prix_unitaire;
        tr.querySelector(".ln-amount").textContent = formatEuros(montant);
        return { designation, quantite, unite, prix_unitaire, montant };
      });
    }

    function recalculate() {
      const lignes = currentLines();
      const totalHt = lignes.reduce((sum, l) => sum + l.montant, 0);
      const remisePct = parseFloat(remiseInput.value) || 0;
      const remiseMontant = totalHt * (remisePct / 100);
      const totalHtRemise = totalHt - remiseMontant;
      const tvaPct = parseFloat(tvaInput.value) || 0;
      const totalTva = totalHtRemise * (tvaPct / 100);
      const totalTtc = totalHtRemise + totalTva;

      document.getElementById("totalHt").textContent = formatEuros(totalHt);
      document.getElementById("totalHtRemise").textContent = formatEuros(totalHtRemise);
      document.getElementById("totalTva").textContent = formatEuros(totalTva);
      document.getElementById("totalTtc").textContent = formatEuros(totalTtc);

      const remiseRow = document.getElementById("remiseRow");
      if (remisePct > 0) {
        remiseRow.hidden = false;
        document.getElementById("remiseAmount").textContent = `− ${formatEuros(remiseMontant)}`;
      } else {
        remiseRow.hidden = true;
      }
    }
    recalculate();

    const errorBox = document.getElementById("reviewError");
    const errorText = document.getElementById("reviewErrorText");
    function showReviewError(message) {
      errorText.textContent = message;
      errorBox.hidden = false;
      if (window.lucide) window.lucide.createIcons();
    }
    function hideReviewError() { errorBox.hidden = true; }

    document.getElementById("generatePdfBtn").addEventListener("click", async () => {
      hideReviewError();
      const lignes = currentLines().filter((l) => l.designation && l.quantite > 0);
      if (!lignes.length) {
        showReviewError("Ajoutez au moins une ligne valide (désignation et quantité).");
        return;
      }

      const btn = document.getElementById("generatePdfBtn");
      btn.disabled = true;

      const payload = {
        emetteur: form.emetteur,
        client: form.client,
        numero_facture: form.numero_facture,
        date_facture: form.date_facture,
        date_prestation: form.date_prestation,
        conditions_paiement: form.conditions_paiement,
        lignes,
        tva_taux: parseFloat(tvaInput.value) || 0,
        remise_pourcentage: parseFloat(remiseInput.value) || 0,
      };

      try {
        const response = await fetch("/api/generate-pdf", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

        if (!response.ok) {
          let body;
          try { body = await response.json(); } catch (_e) { body = null; }
          throw new Error(body && body.message ? body.message : "server_error");
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `facture-${form.numero_facture}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
      } catch (err) {
        showReviewError(
          err && err.message && err.message !== "server_error"
            ? err.message
            : "Une erreur est survenue pendant la génération du PDF. Veuillez réessayer."
        );
      } finally {
        btn.disabled = false;
      }
    });
  }

  function formatEuros(value) {
    return value.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " €";
  }

  function escapeAttr(value) {
    const div = document.createElement("div");
    div.textContent = String(value == null ? "" : value);
    return div.innerHTML.replace(/"/g, "&quot;");
  }
})();
