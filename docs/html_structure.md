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
