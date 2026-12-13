{# Cambria 11 et paragraphes justifiés, selon le modèle Word BCBA séparé. #}
{%- macro rubrique(section, niveau, rubrique_principale=false, espacer=false) -%}
{% if section.titre %}
<h{{ niveau }} style="font:bold 11pt Cambria,Georgia,serif;text-decoration:underline;text-align:justify;line-height:normal;margin:{{ '13pt' if espacer or section.espacement_avant else '0' }} 0 0;break-after:avoid;page-break-after:avoid">{{ section.titre }}</h{{ niveau }}>
{% endif %}
{% for ligne in section.lignes %}
<p style="font:11pt Cambria,Georgia,serif;text-align:justify;line-height:normal;margin:0">{% for segment in ligne.splitlines() %}{% if not loop.first %}<br>{% endif %}{{ segment }}{% endfor %}</p>
{% endfor %}
{% for sous in section.sous %}
{{ rubrique(sous, [niveau + 1, 5] | min, false, rubrique_principale and not loop.first) }}
{% endfor %}
{%- endmacro -%}

{%- macro rendre_placenta_gemellaire(section, niveau=2) -%}
<section class="placenta-gemellaire-word" style="font:11pt Cambria,Georgia,serif;text-align:justify;line-height:normal;white-space:normal;color:#000">
{{ rubrique(section, niveau, true) }}
</section>
{%- endmacro -%}
