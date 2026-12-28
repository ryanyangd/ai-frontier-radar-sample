# AI frontier radar: public sample

A sample of a daily brief site, in English and Simplified Chinese. All content is made up to show the layout. It is not news.

One page is added a day. The last 7 days are in the navigation, and older pages move to a searchable archive at the same address.

Preview it locally (Python 3.13, nothing to install):

    python web/build.py --data data/sample --out dist
    python -m http.server --directory dist
