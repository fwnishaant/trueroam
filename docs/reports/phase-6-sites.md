# Phase 6: official sites and emergency numbers

Checked on 2026-12-23 for the 27 new countries. 161 entries are in `config/official_sites.yaml`, and 59 emergency numbers in `config/fact_overrides.yaml`.

**How a site got in.** It was opened, and either its own page says who runs it, or its address is reserved for that country's government (such as `go.id`). Every country has at least one site for entry rules and one for tourism or weather.

**How a number got in.** Read from the country's "Getting help" page on GOV.UK, and for the United Kingdom from its own government page. A second run read the 57 GOV.UK numbers again and found each on its page.

## Left out

| Site | Why |
|---|---|
| welcomenepal.com | **It now leads to a gambling site.** It used to be Nepal's tourism site |
| grandegyptianmuseum.org | Says it is run by volunteers |
| visit-gem.com (Grand Egyptian Museum tickets) | Does not say who runs it |
| visitsingapore.com, srilanka.travel, visitmexico.com | Call themselves official, but do not say who runs them. The Singapore Tourism Board and Sri Lanka's tourism authority are listed instead |
| brazil.vfsevisa.com | A private company's visa site. No government page naming it was found |
| enr.gov.eg (Egyptian railways) | Shows only a login page |
| changiairport.com | Its page does not say who runs it |

**Blocked or asking for a robot check** (these are not bypassed): france-visas.gouv.fr, travel.state.gov, immigration.govt.nz, visitdubai.com, goturkiye.com, visitmaldives.com, foreign.gov.mv, mtcc.mv, sncf-connect.com, sncf.com, ratp.fr, toureiffel.paris, interior.gob.es, renfe.com, museodelprado.es, visitbritain.com, hrp.org.uk, english-heritage.org.uk, eda.admin.ch, myswitzerland.com, mfa.gr, culture.gov.gr, theacropolismuseum.gr, auswaertiges-amt.de, visitportugal.com, visittheusa.com, amtrak.com, si.edu, sanparks.org, robben-island.org.za, newzealand.com, nzta.govt.nz.

**Not answering:** vietnamtourism.gov.vn, imigrasi.go.id, railway.gov.lk, immigration.gov.np, met.gov.my, colosseo.it, cultura.gov.it, sbb.ch, emy.gr, odysseus.culture.gr, aima.gov.pt, ema.gov.eg, prasa.com, canada.ca, smn.conagua.gob.mx, infraero.gov.br.

## Good to know

- **Three big gaps:** the main visa sites of France, the United States and New Zealand are in the blocked list. Other government sites of these countries are listed. Search can still find the blocked sites, but it will not call them official.
- **No fire number for Sri Lanka.** GOV.UK gives 111 and Canada's government 110.
- **Indonesia:** Canada's government gives only the police number (110). Ambulance (118) and fire (112) come from GOV.UK alone.
- `gov.uk`, `gob.mx` and `gov.br` cover every government site of those countries, on purpose: their immigration pages have no address of their own.
- The sites were opened from India. A site can look different, or be blocked, elsewhere.
