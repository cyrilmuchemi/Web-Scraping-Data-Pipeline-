# HTML Structure Inspection — `books.toscrape.com`

## 1. Catalogue Page Structure

Catalogue pages list products inside `<ol class="row">` with `<li class="col-xs-6 col-sm-4 col-md-3 col-lg-3">` wrappers. Each entry is an `<article class="product_pod">` containing `.image_container`, `p.star-rating`, `h3 > a`, and `.product_price`.

## 2. Product Card Structure

```html
<article class="product_pod">
  <div class="image_container">
    <a href="catalogue/sample-book-one_1001/index.html">
      <img src="media/cache/sample_one/thumb.jpg" alt="Sample Book One" class="thumbnail" />
    </a>
  </div>
  <p class="star-rating Three">...</p>
  <h3><a href="catalogue/sample-book-one_1001/index.html" title="Sample Book One: Full Edition">Sample Book One...</a></h3>
  <div class="product_price">
    <p class="price_color">£51.77</p>
    <p class="instock availability">In stock</p>
  </div>
</article>
```

## 3. Product Detail Page Structure

Core fields sit in `.product_main`, breadcrumbs in `ul.breadcrumb`, description after `#product_description`, and metadata in `table.table-striped`.

## 4. Pagination Structure

Pagination lives in `ul.pager` (`li.next a`, `li.previous a`, `li.current`).

## 5. Field-to-HTML Mapping

- Title: `h3 > a[title]` (strip whitespace)
- Price: `p.price_color` (strip currency, parse float)
- Availability: `p.instock.availability` (normalize text)
- Rating: `p.star-rating` class token (`One`-`Five` to `1`-`5`)
- Product URL: `h3 > a[href]` (`urljoin`)
- Image URL: `.image_container img[src]` (`urljoin`)
- Next page: `ul.pager li.next a[href]`

## 6. Potential Parsing Challenges

Truncated titles, CSS class ratings, missing/malformed cards, and relative path resolution.
