# Thrive at Home Institute: website

A static website (plain HTML/CSS/JS, no build step) for Thrive at Home Institute, a care navigation and referral service that helps seniors, injured patients and families find and arrange the home care they qualify for.

## Pages
| File | Purpose |
|---|---|
| `index.html` | Home: hero, how it works, services, "why us", call-back form, FAQ |
| `check.html` | **Benefits checker**: 4-step questionnaire → personalized results → sign-up form |
| `services.html` | Full services library with filters (generated from `assets/js/services-data.js`) |
| `about.html` | Who we are, for families & caregivers, provider standards, values |
| `privacy.html` | Privacy policy, terms & disclosures (**draft, have counsel review**) |

## Logo files (`assets/img/`)
- `logo.svg`: full color, for light backgrounds
- `logo-white.svg`: for dark backgrounds
- `logo-mark.svg` / `favicon.svg`: icon only (social avatars, favicon)

The wordmark uses the Google fonts **Fraunces** (name) and **Nunito Sans** ("INSTITUTE"). For print and signage, have a designer convert the text to outlines.

Brand colors: Teal `#1F5C55` · Coral `#E07A5F` · Sun `#F2A93B` · Cream `#FBF6EE` · Ink `#1F3B38`

## Before launch: checklist
1. **Phone / email / hours**: edit the top of `assets/js/main.js` (`THRIVE_CONFIG`). The current number `(888) 555-0199` is a placeholder.
2. **Hosting**: deploy the `thrive-at-home/` folder to Netlify (drag-and-drop works). The two forms (`callback`, `eligibility`) use Netlify Forms and appear in the Netlify dashboard automatically. Set up email notifications there.
3. **HIPAA**: the checker collects health information. Before going live, route form submissions to a HIPAA-compliant destination (e.g. a HIPAA-eligible form/CRM vendor that signs a BAA), or confirm your hosting plan supports a BAA.
4. **Legal review**: have a healthcare attorney review `privacy.html`, the footer disclaimer, the TCPA consent language, and your provider-partner agreements (Anti-Kickback / patient-brokering compliance).
5. **Trademark & domain**: run a trademark clearance on "Thrive at Home Institute" and register the domain.
6. Add analytics (e.g. Plausible/GA4) only if you configure it so it doesn't capture health data from the checker.

## Editing services and eligibility rules
All services, their plain-language descriptions, and the matching rules live in `assets/js/services-data.js`. Each service has a `match(a)` function that returns a "why you may qualify" sentence (or `null`). Edit the text or rules there, and both the services page and the checker update.

## Preview locally
```
cd thrive-at-home && python3 -m http.server 8000
# open http://localhost:8000
```
