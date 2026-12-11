{%- macro titre_placenta(niveau=2, titre='Placenta') -%}
<h{{ niveau }} style="font:bold 11pt Calibri,Arial,sans-serif;text-decoration:underline;margin:12pt 0 2pt;break-after:avoid;page-break-after:avoid">{{ titre }}</h{{ niveau }}>
{%- endmacro -%}
{%- macro sous_titre_placenta(titre, niveau) -%}
<h{{ niveau }} style="font:inherit;text-decoration:underline;margin:5pt 0 2pt;break-after:avoid;page-break-after:avoid">{{ titre }}</h{{ niveau }}>
{%- endmacro -%}
{%- macro paragraphes_placenta(lignes) -%}
{% for ligne in lignes if ligne %}<p style="margin:0 0 2pt;white-space:pre-line">{{ ligne }}</p>
{% endfor %}
{%- endmacro -%}
{%- macro rubrique_placenta(section, niveau=3) -%}
<section style="font:11pt Calibri,Arial,sans-serif;text-align:justify;white-space:normal">
{{ sous_titre_placenta(section.titre, niveau) }}
{{ paragraphes_placenta(section.paragraphes | default(section.lignes)) }}
</section>
{%- endmacro -%}
