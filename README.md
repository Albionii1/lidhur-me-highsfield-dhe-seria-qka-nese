# JUMMY – puna e faqes dhe videove

Puna e bërë për JUMMY (Shakovicë, Podujevë). **Një kafshatë. E kupton.**

## Çka ka brenda

| Folderi | Çka është |
|---|---|
| `faqja/` | Faqja test e re (stil aplikacioni): meny me 43 produkte, superofertat, porosi në WhatsApp. Hape `faqja/index.html` në shfletues. |
| `stilet/` | Krahasimi i 3 stileve të para të faqes. |
| `video/` | Video story e Classic Combo (120fps dhe 60fps për Instagram) dhe skripta `make.py` që e krijon nga `poster.png`. |
| `teste/` | `qa.js`: testet automatike të faqes (46 kontrolle me Playwright). |

## Si me e provu faqen

```bash
cd faqja && python3 -m http.server 8766
```

Pastaj hape http://localhost:8766/ . Testet:

```bash
node teste/qa.js
```

## Para se me e vendos live në jummy.online

- Konfirmo orarin (09:00–00:10 çdo ditë) dhe orën e ofertës së mëngjesit.
- Faqja aktuale ka problem me fotot në Chrome (ridrejtim pa fund te `*_optimized@NNN.webp`).
