from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, Numeric, String, Table, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Row

product_tags = Table("product_tags", Base.metadata,
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True))
collection_products = Table("collection_products", Base.metadata,
    Column("collection_id", ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True))


class Category(Row, Base):
    __tablename__ = "categories"
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    art: Mapped[str] = mapped_column(String(30), default="chip")  # illustration used until photos are uploaded
    image_url: Mapped[str | None] = mapped_column(String(500))
    position: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)
    seo_title: Mapped[str | None] = mapped_column(String(120))
    seo_description: Mapped[str | None] = mapped_column(String(300))


class Brand(Row, Base):
    __tablename__ = "brands"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    logo_url: Mapped[str | None] = mapped_column(String(500))
    website: Mapped[str | None] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(default=True)


class TaxClass(Row, Base):
    __tablename__ = "tax_classes"
    name: Mapped[str] = mapped_column(String(80), unique=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    notes: Mapped[str] = mapped_column(String(300), default="")
    __table_args__ = (CheckConstraint("rate >= 0 AND rate <= 100", name="rate_range"),)


class Tag(Row, Base):
    __tablename__ = "tags"
    name: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)


class Collection(Row, Base):
    __tablename__ = "collections"
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(default=True)


class SpecDefinition(Row, Base):
    """A technical field. Attach it to categories so each category asks for its own specs."""
    __tablename__ = "spec_definitions"
    key: Mapped[str] = mapped_column(String(60), unique=True)
    label: Mapped[str] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(20), default="")
    data_type: Mapped[str] = mapped_column(String(10), default="text")  # text | number
    group: Mapped[str] = mapped_column(String(60), default="General")
    category_slugs: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))  # empty = all
    is_filterable: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)


class Product(Row, Base):
    __tablename__ = "products"
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    kind: Mapped[str] = mapped_column(String(10), default="simple")  # simple | kit
    status: Mapped[str] = mapped_column(String(12), default="draft", index=True)  # draft | active | archived
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id", ondelete="RESTRICT"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True)
    tax_class_id: Mapped[int] = mapped_column(ForeignKey("tax_classes.id", ondelete="RESTRICT"))
    hsn_code: Mapped[str] = mapped_column(String(8), default="")
    model_number: Mapped[str] = mapped_column(String(80), default="", index=True)
    short_description: Mapped[str] = mapped_column(String(400), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    video_url: Mapped[str | None] = mapped_column(String(500))
    voltage: Mapped[str] = mapped_column(String(60), default="")
    current: Mapped[str] = mapped_column(String(60), default="")
    power_rating: Mapped[str] = mapped_column(String(60), default="")
    dimensions: Mapped[str] = mapped_column(String(80), default="")
    weight: Mapped[str] = mapped_column(String(40), default="")
    material: Mapped[str] = mapped_column(String(80), default="")
    compatibility: Mapped[str] = mapped_column(Text, default="")
    # Verified electrical facts used by the rule-based compatibility checker.
    electrical: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default=text("'{}'::jsonb"))
    package_contents: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    pin_configuration: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    sample_code: Mapped[str] = mapped_column(Text, default="")
    manufacturer: Mapped[str] = mapped_column(Text, default="")
    country_of_origin: Mapped[str] = mapped_column(String(60), default="", index=True)
    importer: Mapped[str] = mapped_column(Text, default="", server_default="")  # name and address, required for imported goods
    net_quantity: Mapped[str] = mapped_column(String(60), default="", server_default="")
    warranty: Mapped[str] = mapped_column(String(300), default="")
    art: Mapped[str | None] = mapped_column(String(30))
    ship_weight_g: Mapped[int] = mapped_column(default=100)
    ship_length_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1), default=10)
    ship_width_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1), default=10)
    ship_height_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1), default=5)
    shipping_class: Mapped[str] = mapped_column(String(20), default="standard")  # standard | lithium | hazardous
    kit_discount_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    seo_title: Mapped[str | None] = mapped_column(String(120))
    seo_description: Mapped[str | None] = mapped_column(String(300))
    is_demo: Mapped[bool] = mapped_column(default=False)
    published_at: Mapped[datetime | None] = mapped_column(index=True)
    sold_count: Mapped[int] = mapped_column(default=0)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=0)
    rating_count: Mapped[int] = mapped_column(default=0)
    search_text: Mapped[str] = mapped_column(Text, default="")
    search_vector: Mapped[Any | None] = mapped_column(TSVECTOR)

    brand: Mapped[Brand | None] = relationship(lazy="joined")
    category: Mapped[Category] = relationship(lazy="joined")
    tax_class: Mapped[TaxClass] = relationship(lazy="joined")
    variants: Mapped[list["ProductVariant"]] = relationship(back_populates="product", cascade="all, delete-orphan",
                                                            order_by="ProductVariant.position", lazy="selectin")
    images: Mapped[list["ProductImage"]] = relationship(cascade="all, delete-orphan", order_by="ProductImage.position",
                                                        lazy="selectin")
    specs: Mapped[list["ProductSpec"]] = relationship(cascade="all, delete-orphan")
    documents: Mapped[list["ProductDocument"]] = relationship(cascade="all, delete-orphan")
    tags: Mapped[list[Tag]] = relationship(secondary=product_tags)
    kit_items: Mapped[list["KitItem"]] = relationship(cascade="all, delete-orphan", foreign_keys="KitItem.kit_id",
                                                      order_by="KitItem.position")
    __table_args__ = (
        Index("ix_products_search_vector", "search_vector", postgresql_using="gin"),
        Index("ix_products_search_trgm", "search_text", postgresql_using="gin",
              postgresql_ops={"search_text": "gin_trgm_ops"}),
        CheckConstraint("ship_weight_g > 0", name="ship_weight_positive"),
    )


class ProductVariant(Row, Base):
    __tablename__ = "product_variants"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    sku: Mapped[str] = mapped_column(String(60), unique=True)
    barcode: Mapped[str | None] = mapped_column(String(60), unique=True)
    title: Mapped[str] = mapped_column(String(120), default="")
    options: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default=text("'{}'::jsonb"))
    price: Mapped[Decimal]  # regular price, GST inclusive
    sale_price: Mapped[Decimal | None]
    cost_price: Mapped[Decimal | None]  # never leaves the admin API
    min_qty: Mapped[int] = mapped_column(default=1)
    max_qty: Mapped[int] = mapped_column(default=100)
    low_stock_threshold: Mapped[int] = mapped_column(default=5)
    is_active: Mapped[bool] = mapped_column(default=True)
    position: Mapped[int] = mapped_column(default=0)
    product: Mapped[Product] = relationship(back_populates="variants", lazy="joined")
    tiers: Mapped[list["PriceTier"]] = relationship(cascade="all, delete-orphan", order_by="PriceTier.min_qty",
                                                    lazy="selectin")
    __table_args__ = (
        CheckConstraint("price >= 0 AND (sale_price IS NULL OR (sale_price >= 0 AND sale_price <= price))", name="price_valid"),
        CheckConstraint("min_qty >= 1 AND max_qty >= min_qty", name="qty_valid"),
    )

    @property
    def label(self) -> str:
        return f"{self.product.name} ({self.title})" if self.title else self.product.name


class PriceTier(Row, Base):
    __tablename__ = "price_tiers"
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"), index=True)
    min_qty: Mapped[int]
    unit_price: Mapped[Decimal]
    __table_args__ = (UniqueConstraint("variant_id", "min_qty"), CheckConstraint("min_qty > 1", name="min_qty"))


class ProductImage(Row, Base):
    __tablename__ = "product_images"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    alt: Mapped[str] = mapped_column(String(200), default="")
    position: Mapped[int] = mapped_column(default=0)


class ProductSpec(Row, Base):
    __tablename__ = "product_specs"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    definition_id: Mapped[int] = mapped_column(ForeignKey("spec_definitions.id", ondelete="RESTRICT"))
    value: Mapped[str] = mapped_column(String(300))
    numeric_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    definition: Mapped[SpecDefinition] = relationship(lazy="joined")
    __table_args__ = (UniqueConstraint("product_id", "definition_id"), Index("ix_specs_lookup", "definition_id", "value"))


class ProductDocument(Row, Base):
    __tablename__ = "product_documents"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # datasheet | manual | circuit | code | other
    title: Mapped[str] = mapped_column(String(160))
    url: Mapped[str] = mapped_column(String(500))


class ProductLink(Row, Base):
    """Merchandised links: related products, compatible accessories, bought together, replacements."""
    __tablename__ = "product_links"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    target_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="accessory")  # related | accessory | bundle | replacement
    __table_args__ = (UniqueConstraint("product_id", "target_id", "kind"),)


class KitItem(Row, Base):
    __tablename__ = "kit_items"
    kit_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="RESTRICT"), index=True)
    qty: Mapped[int] = mapped_column(default=1)
    is_optional: Mapped[bool] = mapped_column(default=False)
    max_qty: Mapped[int] = mapped_column(default=10)
    alternatives: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))  # variant ids
    note: Mapped[str] = mapped_column(String(200), default="")
    position: Mapped[int] = mapped_column(default=0)
    variant: Mapped[ProductVariant] = relationship(lazy="joined")
    __table_args__ = (UniqueConstraint("kit_id", "variant_id"), CheckConstraint("qty > 0", name="qty"))


class SearchSynonym(Row, Base):
    __tablename__ = "search_synonyms"
    term: Mapped[str] = mapped_column(String(60), unique=True)
    expansions: Mapped[list[Any]] = mapped_column(default=list)


class SearchLog(Row, Base):
    __tablename__ = "search_logs"
    query: Mapped[str] = mapped_column(String(200), index=True)
    result_count: Mapped[int]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
