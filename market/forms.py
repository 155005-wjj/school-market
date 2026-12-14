from django import forms

from core.constants import PROHIBITED_KEYWORDS
from market.models import Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "title", "category", "original_price", "price", "condition",
            "trade_method", "campus", "location", "description",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "例如：九成新机械键盘", "maxlength": 60}),
            "original_price": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "price": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
            "location": forms.TextInput(attrs={"placeholder": "例如：大学生活动中心"}),
            "description": forms.Textarea(attrs={
                "rows": 5, "maxlength": 1000, "data-maxlength": "1000",
                "placeholder": "请描述使用情况、配件、瑕疵和交易方式",
            }),
        }
        labels = {
            "title": "商品标题",
            "category": "商品类别",
            "original_price": "原价（元）",
            "price": "售价（元）",
            "condition": "成色",
            "trade_method": "交易方式",
            "campus": "校区",
            "location": "交易地点",
            "description": "商品描述",
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("商品标题不能为空")
        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) < 5:
            raise forms.ValidationError("商品描述至少 5 个字符")
        return description

    def clean(self):
        cleaned = super().clean()
        text = f"{cleaned.get('title', '')}{cleaned.get('description', '')}"
        for keyword in PROHIBITED_KEYWORDS:
            if keyword in text:
                raise forms.ValidationError("内容包含违禁或违规信息，无法发布")
        original = cleaned.get("original_price")
        price = cleaned.get("price")
        if original is not None and price is not None and original and price > original:
            self.add_error("price", "售价不能高于原价")
        return cleaned
