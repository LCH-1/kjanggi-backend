from django import forms
from django.utils.translation import gettext_lazy as _

from unfold.forms import AuthenticationForm as UnfoldAuthenticationForm
from unfold.widgets import BASE_INPUT_CLASSES


class OrderForm(forms.ModelForm):
    order = forms.ChoiceField(label="order", choices=(), required=True)
    is_order_form = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.model = self.instance._meta.model
        dynamic_choices = list(self.model.objects.order_by("order").values_list("order", flat=True))
        dynamic_choices = [(x, i) for i, x in enumerate(dynamic_choices, 1)]

        if dynamic_choices:
            last_order = tuple(x+1 for x in dynamic_choices[-1])
        else:
            last_order = (1, 1)
        # dynamic_choices = list(self.model.objects.order_by("-order").values_list("order", "order"))
        # last_order = dynamic_choices[0][0] + 1

        if not self.instance.pk:
            dynamic_choices.append(last_order)
            # dynamic_choices.insert(0, (last_order, last_order))
            self.fields["order"].choices = dynamic_choices
            self.fields["order"].initial = last_order

        else:
            self.fields["order"].choices = dynamic_choices


class AuthenticationForm(UnfoldAuthenticationForm):
    error_messages = {
        **UnfoldAuthenticationForm.error_messages,
        "otp_not_set": _(
            "OTP 코드가 설정되지 않았습니다. 관리자에게 문의해주세요."
        ),
        "empty_otp": _(
            "OTP 코드를 입력해주세요."
        ),
        "invalid_otp": _(
            "OTP 코드가 올바르지 않습니다."
        ),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        otp_code = forms.CharField(
            label="OTP Code",
            strip=True,
            widget=forms.TextInput(attrs={"autocomplete": "otp"}),
        )
        otp_code.widget.attrs["class"] = " ".join(BASE_INPUT_CLASSES)
        self.fields["otp_code"] = otp_code

    def clean(self):
        from pyotp import TOTP

        otp_code = self.cleaned_data.get("otp_code")
        if len(otp_code) != 6 or not otp_code.isdigit():
            self.fields["password"].widget.render_value = True

            raise forms.ValidationError(
                self.error_messages["invalid_otp"],
                code="invalid_otp",
            )

        cleaned_data = super().clean()

        user = self.get_user()

        if not user.otp_key:
            raise forms.ValidationError(
                self.error_messages["otp_not_set"],
                code="otp_not_set",
            )

        totp = TOTP(user.otp_key)
        if not totp.verify(otp_code, valid_window=1):
            self.fields["password"].widget.render_value = True
            raise forms.ValidationError(
                self.error_messages["invalid_otp"],
                code="invalid_otp",
            )

        return cleaned_data
