# HTML Structure Inspection - books.toscrape.com

## 1. Catalogue Page Structure
Cards live inside ol.row > li > article.product_pod.

## 2. Product Card Structure
Contains .image_container, p.star-rating, h3 > a[title], and .product_price.

## 3. Product Detail Page Structure
Core fields sit in .product_main, breadcrumbs in ul.breadcrumb, description after #product_description, specs in table.table-striped.

## 4. Pagination Structure
Pagination sits in ul.pager with li.next a (relative URL, omitted on final page) and li.previous a.

## 5. Field-to-HTML Mapping
Title: h3 > a[title] | Price: p.price_color | Availability: p.instock.availability | Rating: p.star-rating | URL: h3 > a[href] | Image: img[src] | Count: article.product_pod | Next: li.next a[href].

## 6. Potential Parsing Challenges
Truncated visible titles, word-based rating classes, missing/malformed cards, and urljoin resolution across / and /catalogue/.
