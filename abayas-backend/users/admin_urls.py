from django.urls import path

from . import admin_views as v

urlpatterns = [
    path('stats/',                    v.AdminStatsView.as_view(),               name='admin_stats'),
    path('revenue/',                  v.RevenueDataView.as_view(),              name='admin_revenue'),

    path('orders/',                   v.AdminOrdersView.as_view(),              name='admin_orders'),
    path('orders/export/',            v.AdminOrdersExportView.as_view(),        name='admin_orders_export'),
    path('orders/<int:pk>/',          v.AdminOrderUpdateView.as_view(),         name='admin_order_update'),

    path('products/',                 v.AdminProductsView.as_view(),            name='admin_products'),
    path('products/<int:pk>/',        v.AdminProductDetailView.as_view(),       name='admin_product_detail'),
    path('products/<int:pk>/images/', v.AdminProductImagesView.as_view(),       name='admin_product_images'),
    path('images/<int:pk>/primary/',  v.AdminProductImagePrimaryView.as_view(), name='admin_image_primary'),
    path('images/<int:pk>/delete/',   v.AdminProductImageDeleteView.as_view(),  name='admin_image_delete'),

    path('users/',                    v.AdminUsersView.as_view(),               name='admin_users'),
    path('users/<int:pk>/toggle/',    v.AdminUserToggleView.as_view(),          name='admin_user_toggle'),

    path('categories/',               v.CategoryList.as_view(),                 name='admin_categories'),
    path('categories/<int:pk>/',      v.CategoryDetail.as_view(),               name='admin_category'),
    path('colors/',                   v.ColorList.as_view(),                    name='admin_colors'),
    path('colors/<int:pk>/',          v.ColorDetail.as_view(),                  name='admin_color'),
    path('sizes/',                    v.SizeList.as_view(),                     name='admin_sizes'),
    path('sizes/<int:pk>/',           v.SizeDetail.as_view(),                   name='admin_size'),
    path('coupons/',                  v.CouponList.as_view(),                   name='admin_coupons'),
    path('coupons/<int:pk>/',         v.CouponDetail.as_view(),                 name='admin_coupon'),
    path('wilayas/',                  v.AdminWilayasView.as_view(),             name='admin_wilayas'),
    path('wilayas/<int:pk>/',         v.AdminWilayaDetailView.as_view(),        name='admin_wilaya'),
    path('reviews/',                  v.AdminReviewsView.as_view(),             name='admin_reviews'),
    path('reviews/<int:pk>/',         v.AdminReviewDetailView.as_view(),        name='admin_review'),
]
