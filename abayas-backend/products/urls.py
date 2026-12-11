from django.urls import path

from .views import (
    CategoryListView,
    ColorListView,
    FavoriteDeleteView,
    FavoriteListView,
    ProductDetailView,
    ProductListView,
    ProductReviewsView,
    SimilarProductsView,
    SizeListView,
)

urlpatterns = [
    path('',                            ProductListView.as_view(),     name='product_list'),
    path('categories/list/',            CategoryListView.as_view(),    name='category_list'),
    path('colors/list/',                ColorListView.as_view(),       name='color_list'),
    path('sizes/list/',                 SizeListView.as_view(),        name='size_list'),
    path('favorites/',                  FavoriteListView.as_view(),    name='favorite_list'),
    path('favorites/<int:product_id>/', FavoriteDeleteView.as_view(),  name='favorite_delete'),
    path('<slug:slug>/',                ProductDetailView.as_view(),   name='product_detail'),
    path('<slug:slug>/similar/',        SimilarProductsView.as_view(), name='product_similar'),
    path('<slug:slug>/reviews/',        ProductReviewsView.as_view(),  name='product_reviews'),
]
