{% from 'placenta_rubriques.inc' import titre_placenta %}
{% macro titre(t, niveau) %}
{% if placenta_gemellaire_html %}
<h{{ niveau }} style="font:inherit;text-decoration:underline;margin:5pt 0 2pt;break-after:avoid;page-break-after:avoid">{{ t }}</h{{ niveau }}>
{% else %}
{{ t }}
{% endif %}
{% endmacro %}
{% macro paragraphes(lignes) %}
{% for ligne in lignes %}
{% if placenta_gemellaire_html %}
<p style="margin:0 0 2pt;white-space:pre-line">{{ ligne }}</p>
{% else %}
{{ ligne }}
{% endif %}
{% endfor %}
{% endmacro %}

{% if placenta_gemellaire_html %}
<section style="font:11pt Calibri,Arial,sans-serif;text-align:justify;white-space:normal">
{{ titre_placenta(titre='Placenta gémellaire') }}
{% else %}
PLACENTA GÉMELLAIRE
{% endif %}
{% if placenta_gemellaire.renseignements_cliniques %}
{{ titre('Renseignements cliniques', 3) }}
{{ paragraphes(placenta_gemellaire.renseignements_cliniques) }}
{% endif %}
{% set separes = placenta_gemellaire.configuration == 'bcba_separes' %}
{% set echantillonnage = placenta_gemellaire.echantillonnage | default('') %}
{% set distance = placenta_gemellaire.distance | default('') %}
{% if placenta_gemellaire.ensemble or distance or echantillonnage or placenta_gemellaire.placentas | selectattr('macroscopie') | list %}
{{ titre('Macroscopie', 3) }}
{% for ligne in placenta_gemellaire.ensemble %}{{ paragraphes([ligne]) }}{% endfor %}
{% for placenta in placenta_gemellaire.placentas %}
{% if placenta.macroscopie %}
{{ titre(('Placenta jumeau ' if separes else 'Placenta ') ~ loop.index, 4) }}
{{ paragraphes(placenta.macroscopie) }}
{% endif %}
{% endfor %}
{{ paragraphes([echantillonnage or distance] | select | list) }}
{% endif %}
{% if placenta_gemellaire.placentas | selectattr('microscopie') | list
   or (separes and placenta_gemellaire.placentas | selectattr('immunohistochimie') | list) %}
{{ titre('Microscopie', 3) }}
{% for placenta in placenta_gemellaire.placentas %}
{% if placenta.microscopie or placenta.immunohistochimie %}
{{ titre(('Jumeau ' if separes else 'Placenta ') ~ loop.index, 4) }}
{{ paragraphes(placenta.microscopie) }}
{% if placenta.immunohistochimie %}
{{ titre('Étude immunohistochimique', 5) }}
{{ paragraphes(placenta.immunohistochimie) }}
{% endif %}
{% endif %}
{% endfor %}
{% endif %}
{% if placenta_gemellaire.conclusion %}
{{ titre('Conclusion', 3) }}
{{ paragraphes(placenta_gemellaire.conclusion) }}
{% endif %}
{% if placenta_gemellaire_html %}
</section>
{% endif %}
