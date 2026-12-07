import os
from django import forms
from .models import PrintOrder, PaperSize, ColorMode, PrintSide


ALLOWED_EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png']
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={
            'class': 'form-control',
            'id': 'documentUploadInput',
            'accept': '.pdf,.jpg,.jpeg,.png',
            'multiple': True
        }))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_clean(d, initial) for d in data]
        else:
            result = [single_clean(data, initial)] if data else []
        return result


class DocumentUploadForm(forms.Form):
    document = MultipleFileField(required=True)

    def clean_document(self):
        docs = self.cleaned_data.get('document')
        if not docs:
            raise forms.ValidationError("Please select at least one document or image to upload.")

        for doc in docs:
            ext = os.path.splitext(doc.name)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise forms.ValidationError(
                    f"Unsupported file format '{ext}' in '{doc.name}'. Allowed: PDF, JPG, JPEG, PNG."
                )

            if doc.size > MAX_FILE_SIZE_BYTES:
                raise forms.ValidationError(f"File '{doc.name}' exceeds maximum limit of 50 MB.")

        return docs


class PrintConfigurationForm(forms.ModelForm):
    class Meta:
        model = PrintOrder
        fields = [
            'paper_size', 'color_mode', 'print_side', 'orientation',
            'copies', 'page_range_type', 'custom_page_range',
            'paper_quality', 'binding', 'lamination', 'is_urgent',
            'special_instructions'
        ]
        widgets = {
            'paper_size': forms.Select(attrs={'class': 'form-select', 'id': 'id_paper_size'}),
            'color_mode': forms.Select(attrs={'class': 'form-select', 'id': 'id_color_mode'}),
            'print_side': forms.Select(attrs={'class': 'form-select', 'id': 'id_print_side'}),
            'orientation': forms.Select(attrs={'class': 'form-select', 'id': 'id_orientation'}),
            'copies': forms.NumberInput(attrs={'class': 'form-control', 'id': 'id_copies', 'min': 1, 'max': 500}),
            'page_range_type': forms.Select(attrs={'class': 'form-select', 'id': 'id_page_range_type'}),
            'custom_page_range': forms.TextInput(attrs={
                'class': 'form-control',
                'id': 'id_custom_page_range',
                'placeholder': 'e.g. 1-5, 8, 11-14'
            }),
            'paper_quality': forms.Select(attrs={'class': 'form-select', 'id': 'id_paper_quality'}),
            'binding': forms.Select(attrs={'class': 'form-select', 'id': 'id_binding'}),
            'lamination': forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_lamination'}),
            'is_urgent': forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_is_urgent'}),
            'special_instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'id': 'id_special_instructions',
                'rows': 2,
                'placeholder': 'Any specific instructions for Xerox shop staff...'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['paper_size'].queryset = PaperSize.objects.filter(is_active=True)
        if not self.initial.get('paper_size'):
            default_a4 = PaperSize.objects.filter(name='A4').first()
            if default_a4:
                self.fields['paper_size'].initial = default_a4


class CustomerCheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your Full Name (e.g. Urvish Patel)',
            'id': 'id_full_name'
        })
    )
    phone = forms.CharField(
        max_length=15,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mobile Number (for order SMS & collection)',
            'id': 'id_phone'
        })
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email Address (optional, for invoice)',
            'id': 'id_email'
        })
    )
