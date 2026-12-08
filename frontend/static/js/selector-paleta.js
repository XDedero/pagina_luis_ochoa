const selectorPaleta = document.querySelector('[data-selector-paleta]');

if (selectorPaleta) {
    const html = document.documentElement;
    selectorPaleta.addEventListener('change', evento => {
        const opcion = evento.target.closest('input[name="paleta_colores"]');
        if (opcion) {
            html.dataset.paleta = opcion.value;
        }
    });
}
