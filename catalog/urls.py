from django.urls import path

from . import shop_views, views

app_name = "catalog"

urlpatterns = [
    path("", views.home, name="home"),
    path("products/", views.product_list, name="product_list"),
    path("products/<slug:slug>/", shop_views.product_detail, name="product_detail"),
    path("member/tier/", shop_views.set_tier, name="set_tier"),
    path("cart/", shop_views.cart_view, name="cart"),
    path("cart/add/<slug:slug>/", shop_views.cart_add, name="cart_add"),
    path("cart/clear/", shop_views.cart_clear, name="cart_clear"),
    path("order/", shop_views.order_create, name="order_create"),
    path("order/<int:order_id>/", shop_views.order_complete, name="order_complete"),
]
