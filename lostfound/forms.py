from django import forms

from lostfound.models import Item


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "kind", "title", "category", "event_time", "campus", "building", "floor",
            "location_detail", "description", "brand_model", "color",
            "contact_name", "contact", "storage_location",
        ]
        widgets = {
            "kind": forms.Select(),
            "title": forms.TextInput(attrs={"placeholder": "例如：蓝色保温杯", "maxlength": 60}),
            "event_time": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M",
            ),
            "building": forms.TextInput(attrs={"placeholder": "例如：图书馆"}),
            "floor": forms.TextInput(attrs={"placeholder": "例如：三层"}),
            "location_detail": forms.TextInput(attrs={"placeholder": "例如：阅览区服务台"}),
            "description": forms.Textarea(attrs={
                "rows": 5, "maxlength": 800, "data-maxlength": "800",
                "placeholder": "请描述颜色、品牌、磨损、内含物等可核验特征",
            }),
            "brand_model": forms.TextInput(attrs={"placeholder": "选填"}),
            "color": forms.TextInput(attrs={"placeholder": "选填"}),
            "contact_name": forms.TextInput(attrs={"placeholder": "联系人姓名"}),
            "contact": forms.TextInput(attrs={"placeholder": "手机号或微信号"}),
            "storage_location": forms.TextInput(attrs={
                "placeholder": "拾取物品建议填写暂存位置",
            }),
        }
        labels = {
            "kind": "信息类型",
            "title": "物品名称",
            "category": "物品类别",
            "event_time": "遗失或拾取时间",
            "campus": "校区",
            "building": "楼栋",
            "floor": "楼层",
            "location_detail": "详细地点",
            "description": "特征描述",
            "brand_model": "品牌型号",
            "color": "颜色",
            "contact_name": "联系人",
            "contact": "联系方式",
            "storage_location": "暂存位置",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["event_time"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.fields["event_time"].required = True

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("物品名称不能为空")
        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) < 5:
            raise forms.ValidationError("特征描述至少 5 个字符")
        return description

    def clean_contact(self):
        contact = self.cleaned_data["contact"].strip()
        if len(contact) < 5:
            raise forms.ValidationError("请填写有效的联系方式")
        return contact
