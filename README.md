# Dog Training Elite of Sandhills website

The site for www.dogtrainingpinehurst.com, replacing the Hibu site on the same domain with the same URLs,
titles, descriptions and copy. Jekyll on GitHub Pages, built the same way as the Wilmington site.

**Where things live (each value exists once):**

| What | File |
| --- | --- |
| Business details, phone, address, hours, towns, claims, launch settings | `_config.yml` |
| Service pages list: menu, home cards, footer links, related services | `_data/services.yml` |
| About text, FAQs, reviews, gallery | `_data/about.yml`, `_data/faqs.yml`, `_data/reviews.yml`, `_data/gallery.yml` |
| Google star rating in the header and on /reviews | `google_rating`, `google_review_count`, `google_rating_checked`, `google_profile_url` in `_config.yml`. Typed in, not live: update all three values when the Google Business Profile changes (`check_launch.py` reminds you after 60 days) |
| Header, menu, footer, head tags, GTM | `_layouts/base.html` |
| Service page template, content pages, blog posts, old-URL redirects | `_layouts/service.html`, `page.html`, `post.html`, `redirect.html` |
| Lead form (Pipedrive + ad attribution), hero, callout, structured data | `_includes/` |
| Styles | `assets/css/site.css` |
| Photo sources and the Hibu file each comes from | `tools/image_map.yml` |
| Home hero photo: the file, where it came from, its license, and where the dog is in it | `_data/home_hero.yml`. A studio photo on plain white; `tools/hero_art.py` removes the white so the dog stands on the hero's blue, between the headline and the form. To change it: `python3 tools/hero_art.py . --import <file>`, update the numbers in `_data/home_hero.yml`, then `python3 tools/hero_art.py .` to remake the cut-out and the link preview image |

**Checks (run before every delivery; the toolkit is in `tools/`, excluded from the site):**

```bash
python3 tools/jbuild.py . /tmp/site                       # build (Jekyll emulator)
python3 tools/check_parity.py /tmp/site <hibu_mirror_dir>  # every Hibu URL, title, description and sentence kept
python3 tools/sweep.py . /tmp/site                         # links, H1s, canonicals, schema, leftovers, dashes
python3 tools/pages_server.py /tmp/site 8765 &             # serve like GitHub Pages
node tools/browser_check.mjs /tmp/site /tmp/shots          # every page at phone and desktop sizes
python3 tools/check_launch.py .                            # launch gate: fails until the site can go live
python3 tools/images.py import . <download_dir>            # Hibu photos -> images/ (JPEG, 1920 px max)
python3 tools/hero_art.py . --check                        # home hero photo, its numbers and derived images agree
```

`staging: true` in `_config.yml` puts noindex on every page while the site is reviewed on
staging.dogtrainingpinehurst.com. It goes false in the cutover commit, with the custom domain switched to www.
