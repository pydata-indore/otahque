"""The registrations app's forms."""
from django import forms
from django.core.validators import URLValidator
from django.forms.models import (
    BaseInlineFormSet, inlineformset_factory,
)
from django.utils.translation import gettext_lazy as _
from phonenumber_field.formfields import PhoneNumberField

from accounts.forms import PHONE_HELP
from accounts.models import Profile
from events.forms import PartsForm
from events.models import Event

from .models import Registration, RegistrationQuestion

Kind = RegistrationQuestion.Kind
CHOICE_KINDS = (Kind.SINGLE, Kind.SEVERAL)
# Answers are short; a long one is refused (D38.5).
ANSWER_LIMIT = 500
WEB_ONLY = URLValidator(schemes=['http', 'https'])


class MyPlacesForm(PartsForm):
    """My registrations' filters (Chapter 36)."""

    def __init__(self, *args, **kwargs):
        """Name My registrations' parts."""
        super().__init__(*args, **kwargs)
        self.fields['show'].choices = [
            ('registered', _('Registered')),
            ('cancelled', _('Cancelled')),
            ('past', _('Past')),
        ]


def has_answers(question):
    """Return True if any place has answered question."""
    return Registration.objects.filter(
        event=question.event_id,
        answers__has_key=question.key,
    ).exists()


def answered_choices(question):
    """Return the choices someone has already chosen."""
    key = question.key
    chosen = set()
    for answers in Registration.objects.filter(
            event=question.event_id
    ).values_list('answers', flat=True):
        value = answers.get(key)
        if isinstance(value, str):
            chosen.add(value)
        elif isinstance(value, list):
            chosen.update(value)
    return chosen


class QuestionForm(forms.ModelForm):
    """One question in an event's question builder."""

    class Meta:
        model = RegistrationQuestion
        fields = ['label', 'kind', 'choices', 'help_text',
                  'required']
        labels = {'label': 'Question',
                  'help_text': 'Hint for members'}
        widgets = {
            'choices': forms.Textarea(attrs={'rows': 3}),
        }

    def clean(self):
        """Check the choices; an agreement is required."""
        cleaned = super().clean()
        kind = cleaned.get('kind')
        lines = [line.strip() for line
                 in cleaned.get('choices', '').splitlines()
                 if line.strip()]
        if kind in CHOICE_KINDS and len(lines) < 2:
            self.add_error('choices', 'Give at least two '
                           'choices, one on each line.')
        if kind == Kind.AGREEMENT:
            cleaned['required'] = True
        if (self.instance.pk and 'kind' in self.changed_data
                and has_answers(self.instance)):
            self.add_error('kind', 'This question has answers, '
                           'so its kind stays. To change it, '
                           'remove this question and add a '
                           'new one.')
        if self.instance.pk and kind in CHOICE_KINDS:
            kept = set(lines)
            for gone in sorted(answered_choices(self.instance)
                               - kept):
                self.add_error('choices', f'"{gone}" has '
                               'answers, so it stays. To '
                               'change it, remove this '
                               'question and add a new one.')
        return cleaned


class BaseQuestionFormSet(BaseInlineFormSet):
    """An event's questions, in order; removing archives.

    Archived questions are not shown and do not count
    towards the ten allowed.
    """

    def __init__(self, *args, **kwargs):
        """Show only questions still asked."""
        kwargs.setdefault(
            'queryset',
            RegistrationQuestion.objects.filter(archived=False),
        )
        super().__init__(*args, **kwargs)

    def add_fields(self, form, index):
        """Say what removing a question does."""
        super().add_fields(form, index)
        if 'DELETE' in form.fields:
            form.fields['DELETE'].label = (
                'Remove (its answers are kept)'
            )

    def clean(self):
        """Refuse more than ten questions still asked.

        max_num counts only the forms sent; saved questions
        left off a forged page count too.
        """
        super().clean()
        if any(self.errors) or self.instance.pk is None:
            return
        sent = [form.instance.pk for form in self.initial_forms]
        kept = [form for form in self.forms
                if form not in self.deleted_forms
                and (form.instance.pk or form.has_changed())]
        unsent = self.instance.questions.filter(
            archived=False
        ).exclude(pk__in=sent).count()
        if unsent + len(kept) > self.max_num:
            raise forms.ValidationError(
                f'Ask at most {self.max_num} questions.'
            )

    def delete_existing(self, obj, commit=True):
        """Archive a removed question; keep its answers."""
        obj.archived = True
        if commit:
            obj.save(update_fields=['archived'])

    def save(self, commit=True):
        """Save, then number the questions in page order."""
        saved = super().save(commit)
        kept = [form.instance for form in self.forms
                if form.instance.pk
                and form not in self.deleted_forms]
        for position, question in enumerate(kept):
            if question.position != position:
                question.position = position
                question.save(update_fields=['position'])
        return saved


QuestionFormSet = inlineformset_factory(
    Event, RegistrationQuestion, form=QuestionForm,
    formset=BaseQuestionFormSet, extra=1, can_delete=True,
    max_num=10, validate_max=True,
)


def field_for(question):
    """Return the form field that asks question."""
    common = {'label': question.label,
              'help_text': question.help_text,
              'required': question.required}
    kind = question.kind
    if kind == Kind.LONG:
        return forms.CharField(widget=forms.Textarea(
            attrs={'rows': 3}), max_length=ANSWER_LIMIT,
            **common)
    if kind == Kind.SINGLE:
        return forms.ChoiceField(
            choices=[(c, c) for c in question.choice_list()],
            widget=forms.RadioSelect, **common)
    if kind == Kind.SEVERAL:
        return forms.MultipleChoiceField(
            choices=[(c, c) for c in question.choice_list()],
            widget=forms.CheckboxSelectMultiple, **common)
    if kind == Kind.YES_NO:
        return forms.ChoiceField(
            choices=[('yes', _('Yes')), ('no', _('No'))],
            widget=forms.RadioSelect, **common)
    if kind == Kind.NUMBER:
        return forms.IntegerField(min_value=0, **common)
    if kind == Kind.LINK:
        return forms.URLField(
            assume_scheme='https', validators=[WEB_ONLY],
            max_length=ANSWER_LIMIT, **common)
    if kind == Kind.AGREEMENT:
        return forms.BooleanField(**common | {
            'required': True})
    return forms.CharField(max_length=ANSWER_LIMIT, **common)


FACT_FIELDS = {
    'company': lambda: forms.CharField(
        label=_('Company'), max_length=100),
    'college': lambda: forms.CharField(
        label=_('College'), max_length=100),
    'website': lambda: forms.URLField(
        label=_('Website'), assume_scheme='https',
        validators=[WEB_ONLY]),
}


class DetailsForm(forms.Form):
    """What an event asks before a member registers (38).

    Built at run time: the phone number and profile facts
    the event asks for, then one field per question, named
    by its key, q_<id>, so a reworded question keeps its
    answers. With
    a registration, it is the form for changing answers:
    no profile fields and no agreements, and a required
    question added after registering is optional (D38.3).
    """

    def __init__(self, *args, event, member,
                 registration=None, **kwargs):
        """Add the fields this event asks for."""
        super().__init__(*args, **kwargs)
        self.member = member
        self.questions = list(
            event.questions.filter(archived=False)
        )
        if registration is None:
            self.ask_profile(event)
        for question in self.questions:
            field = field_for(question)
            if registration is not None:
                if question.kind == Kind.AGREEMENT:
                    continue
                field.required = (
                    field.required and question.added_at
                    <= registration.registered_at
                )
                field.initial = registration.answers.get(
                    question.key
                )
                # The page sends what it showed, so saving
                # changes only what the member changed.
                field.show_hidden_initial = True
            self.fields[question.key] = field

    def ask_profile(self, event):
        """Add the phone and facts, filled from the profile.

        Nothing is saved until the form is: a member who
        has no Profile yet gets one in save_profile().
        """
        profile = Profile.objects.filter(
            user=self.member
        ).first() or Profile()
        if event.phone_required:
            self.fields['phone'] = PhoneNumberField(
                label=_('Phone number'), help_text=PHONE_HELP,
                initial=profile.phone,
            )
        for name in event.asked_facts():
            field = FACT_FIELDS[name]()
            field.initial = getattr(profile, name)
            self.fields[name] = field

    def answers(self, now):
        """Return the answers to keep: {q_<id>: value}.

        An agreement keeps the time it was ticked.
        """
        kept = {}
        for question in self.questions:
            value = self.cleaned_data.get(question.key)
            # Not "value in (..., False)": 0 == False, and a
            # number question may be answered with 0.
            if value is None or value is False or value in (
                    '', []):
                continue
            if question.kind == Kind.AGREEMENT:
                value = {'agreed': True,
                         'at': now.isoformat()}
            kept[question.key] = value
        return kept

    def save_profile(self):
        """Keep the phone number and facts on the profile."""
        names = [name for name in self.fields
                 if not name.startswith('q_')]
        if not names:
            return
        profile = Profile.of(self.member)
        for name in names:
            setattr(profile, name, self.cleaned_data[name])
        profile.full_clean()
        profile.save(update_fields=names)
        # register() reads the member's profile next.
        self.member.profile = profile
