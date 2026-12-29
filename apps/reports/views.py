from urllib.parse import urlencode

from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.core.periods import Period, PeriodForm

from .builders import ReportType, build_report
from .exports import EXPORT_FORMATS


def selected_report_type(request):
    """The report in the address, or the monthly one if missing or unknown."""
    value = request.GET.get("type")
    return ReportType(value) if value in ReportType.values else ReportType.MONTHLY


def report_page(request):
    """Show one report for the chosen period."""
    report_type = selected_report_type(request)
    form = PeriodForm(request.GET)
    period, start, end = form.get_selection(default=Period.THIS_YEAR)
    return render(
        request,
        "reports/report.html",
        {
            "report_type": report_type,
            "report_types": ReportType.choices,
            "report": build_report(report_type, request.user, start, end),
            "form": form,
            "period": period,
            "start": start,
            "end": end,
            # Exact dates, so the file always matches what is on the screen.
            "export_query": urlencode(
                {
                    "type": report_type.value,
                    "period": Period.CUSTOM.value,
                    "date_from": start.isoformat(),
                    "date_to": end.isoformat(),
                }
            ),
        },
    )


def export(request, file_format):
    """Download a report. It is built from request.user, like the page itself."""
    if file_format not in EXPORT_FORMATS:
        raise Http404("Unknown file format")
    form = PeriodForm(request.GET)
    if not form.is_valid():
        # Show the mistake on the report page instead of exporting other dates.
        return redirect(f"{reverse('reports:page')}?{request.GET.urlencode()}")

    report_type = selected_report_type(request)
    _, start, end = form.get_selection(default=Period.THIS_YEAR)
    convert, extension, content_type = EXPORT_FORMATS[file_format]
    report = build_report(report_type, request.user, start, end)

    filename = f"{report_type.value}-report_{start}_to_{end}.{extension}"
    return HttpResponse(
        convert(report),
        content_type=content_type,
        # "attachment" makes the browser download the file.
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
