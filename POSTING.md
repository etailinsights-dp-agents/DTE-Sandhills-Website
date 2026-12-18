# Publishing a blog post

The site builds with Jekyll on GitHub Pages. A post is one markdown file. Merge it to main and the
site rebuilds itself in about a minute: the post page, the /blog index, sitemap.xml, feed.xml and
llms.txt all update automatically. Nothing else needs editing.

## Add a post

1. Create a file in `_posts/` named `YYYY-MM-DD-short-slug.md`. The date must not be in the future,
   or Jekyll will silently skip it. The slug becomes the URL: `/blog/short-slug` (no trailing slash).
2. Start it with this front matter, then write the post in normal markdown below it:

```
---
layout: post
title: "Question-shaped title readers actually type | DTE Sandhills"
description: "One-sentence summary, 140-160 characters. Shows in Google and on the blog index."
h1: "Question-shaped title readers actually type"
author: "Dog Training Elite of Sandhills"
---
```

   `title` is the browser tab and Google title (60 characters or fewer, brand at the end). `h1` is
   the heading on the page and on the /blog index.
3. Open a PR to main. After merge, confirm the post at https://www.dogtrainingpinehurst.com/blog
   (build status is in the repo's Actions tab if anything fails).

## Content rules

- Title is the question; the first paragraph gives the direct answer. AI assistants and Google
  both extract from pages built this way.
- Name Pinehurst and Southern Pines naturally, plus at least one more town from the service area
  (Aberdeen, Whispering Pines, Sanford, Fayetteville, Cameron, Carthage, Vass, Spring Lake and the
  rest of the list in `_config.yml` under `service_area`).
- Link once to the matching service page when one exists (for example, a puppy topic links to
  /puppy-training). The current service pages are listed under "Services" in /llms.txt.
- Review quotes: verbatim only, from `_data/reviews.yml`, at most one per post, attributed by first
  name and "Google review". If that file is empty, no quote.
- NO em dashes, en dashes, ellipsis characters or curly quotes. Sentence case headings. 500 to 900
  words.
- NO prices, offers or guarantee details until Darren confirms them in writing. Training method:
  describe it only as the site does (a balanced training method built for lasting results;
  encouragement and proven techniques; commands practiced until they become reflexes). Don't name
  collars or other training tools. No medical or legal claims beyond the ADA and North
  Carolina service dog basics already on /service-dog-training. For sudden behavior changes, the
  advice is always "see your veterinarian first".
- No staff names, credentials or bios beyond what is already on the site (Troy Chipps, a former
  Marine dog handler, veteran-owned, over 40 years of experience).
- Byline stays "Dog Training Elite of Sandhills" unless Darren says otherwise.

## Topic bank (grounded in our FAQs and service pages)

- What to teach a new puppy in the first week home
- Can my own dog become a service dog?
- PTSD service dog or emotional support animal: what's the difference?
- Why does my dog lunge and bark at other dogs on walks?
- Signs of separation anxiety, and what to do first
- How to stop a dog from barking at the door
- Crate training without the crying
- Helping your dog settle in after a move to the Sandhills

## Clara: publishing run

Cadence is set by Darren. No post merges without Darren's explicit approval on the PR. Follow this
section top to bottom every run; the Add-a-post steps and Content rules above apply in full.

### 1. Pick the topic

- Take the TOP unused item from the Topic bank above. Never reuse a slug or re-cover a topic:
  check `_posts/` first.
- When you take the last item, add three new ones to the bank in the same PR. A valid topic is a
  question a Sandhills dog owner would type into Google or ask an AI assistant, answerable without
  any unverified business fact (no pricing, offers, guarantee terms, staff claims).

### 2. Draft

- One new file in `_posts/`, date = planned merge date, never a future date relative to merge day
  (Jekyll skips future-dated posts with no error; the failure is invisible).
- Every claim about Dog Training Elite of Sandhills must trace to the live site or something Darren
  has stated. Anything you cannot source: leave it out and list it under "Needs Darren" in the PR
  description instead.

### 3. Verify before opening the PR (all must pass)

- Filename matches `^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+\.md$` and the slug is unused
- Front matter has layout, title (60 characters or fewer), description (140-160 characters), h1,
  author
- grep returns NOTHING for: em dash, en dash, the ellipsis character, curly quotes and `\$[0-9]`
- grep finds BOTH: Pinehurst, Southern Pines
- At most one "Google review" attribution, and only if the quote is in `_data/reviews.yml`
- If Ruby/Jekyll is available on your droplet, `bundle exec jekyll build` must succeed. If not,
  the Pages build after merge is the test; then the post-merge checks are mandatory.

### 4. PR protocol

- Changed paths: the ONE new `_posts/` file, plus POSTING.md only when refilling the topic bank.
  Nothing else, ever, in a post PR. See "Do not touch" below.
- PR body: post title, final URL, the topic-bank line consumed, and a "Needs Darren" list (or
  "none").
- Merge with "Create a merge commit", and only after Darren's explicit approval.

### 5. Verify after merge (non-negotiable, in order)

1. Repo Actions tab: build green.
2. `https://www.dogtrainingpinehurst.com/blog/<slug>` renders.
3. /blog lists the new post.
4. /sitemap.xml AND /llms.txt both contain the new URL. Both are auto-generated; if either is
   missing it, the build did not actually run: stop and report.
5. Home page and /schedule-free-assessment spot-check: unchanged, form loads.

Report the five results to Darren with the PR link.

### If a build breaks

Every page on this site is built by Jekyll, so do NOT add a `.nojekyll` file (that serves raw
templates and takes the whole site down). Instead, open the merged PR on GitHub and click
"Revert", then merge the revert PR. The site returns to the last good build in about a minute.
Report to Darren and the external dev. Do not debug by editing layouts or config.

### Escalation

- Pricing, offers, guarantee wording, staff facts, credentials: Darren decides, always.
- Layout, CSS, config, or structural changes a post seems to need: the external dev's lane;
  flag it in the PR, do not make them.
- Two consecutive build failures: stop and escalate to the external dev.

## Do not touch

CNAME, README.md, `_config.yml`, `_data/`, `_layouts/`, `_includes/`, `assets/`, `images/`,
`tools/`, index.html, typ.html, robots.txt, llms.txt, every service page (`layout: service`), and
the redirect pages (`layout: redirect`: request-call-back-form.md, hibu-video-splash.md,
hibu-eng-menu.md). The redirects carry the old Hibu URLs' search history; deleting one loses it.
