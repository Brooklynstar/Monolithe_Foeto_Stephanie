{% from 'placenta_rubriques.inc' import titre_placenta, sous_titre_placenta, paragraphes_placenta %}
{% macro titre(t, niveau) %}
{% if placenta_gemellaire_html %}
{{ sous_titre_placenta(t, niveau) }}
{% else %}
{{ t }}
{% endif %}
{% endmacro %}
{% macro paragraphes(lignes) %}
{% if placenta_gemellaire_html %}
{{ paragraphes_placenta(lignes) }}
{% else %}
{% for ligne in lignes %}{{ ligne }}
{% endfor %}
{% endif %}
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
{{ paragraphes(placenta_gemellaire.ensemble) }}
{% for placenta in placenta_gemellaire.placentas %}
{% if placenta.macroscopie %}
{{ titre(placenta.titre or (('Placenta jumeau ' if separes else 'Placenta ') ~ loop.index), 4) }}
{{ paragraphes(placenta.macroscopie) }}
{% endif %}
{% endfor %}
{{ paragraphes([distance, echantillonnage] | select | list) }}
{% endif %}
{% if placenta_gemellaire.placentas | selectattr('microscopie') | list
   or placenta_gemellaire.placentas | selectattr('immunohistochimie') | list %}
{{ titre('Microscopie', 3) }}
{% for placenta in placenta_gemellaire.placentas %}
{% if placenta.microscopie or placenta.immunohistochimie %}
{{ titre(placenta.titre or (('Jumeau ' if separes else 'Placenta ') ~ loop.index), 4) }}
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
