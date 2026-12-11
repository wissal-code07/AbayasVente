from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Pagination par défaut ; ?page_size=… permet d'en demander davantage (max 1000)."""

    page_size_query_param = 'page_size'
    max_page_size = 1000
