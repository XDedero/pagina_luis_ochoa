const editor = document.querySelector('.editor__formulario');

function actualizarBotones(grupo) {
    const filas = [...grupo.querySelector(':scope > [data-filas]').children];
    const activas = filas.filter(fila => !fila.hidden);
    for (const fila of activas) {
        fila.querySelector(':scope > [data-quitar]').disabled = activas.length <= Number(grupo.dataset.minimo);
    }
    if (grupo.dataset.maximo) {
        grupo.querySelector(':scope > [data-agregar]').disabled = activas.length >= Number(grupo.dataset.maximo);
    }
}

for (const grupo of editor.querySelectorAll('[data-formset]')) {
    actualizarBotones(grupo);
}

editor.addEventListener('click', evento => {
    const boton = evento.target.closest('[data-agregar], [data-quitar]');
    if (!boton) return;

    const grupo = boton.closest('[data-formset]');
    if (boton.hasAttribute('data-agregar')) {
        const prefijo = grupo.dataset.prefijo;
        const total = document.getElementById(`id_${prefijo}-TOTAL_FORMS`);
        const plantilla = grupo.querySelector(':scope > [data-fila-nueva]');
        const filas = grupo.querySelector(':scope > [data-filas]');
        filas.insertAdjacentHTML('beforeend', plantilla.innerHTML.replaceAll(
            `${prefijo}-__prefix__`, `${prefijo}-${total.value}`,
        ));
        total.value = Number(total.value) + 1;
        const nueva = filas.lastElementChild;
        for (const anidado of nueva.querySelectorAll('[data-formset]')) {
            actualizarBotones(anidado);
        }
        nueva.querySelector('input:not([type=hidden]):not([type=checkbox])')?.focus();
    } else {
        const fila = boton.closest('[data-fila]');
        fila.querySelector(':scope > span[hidden] input').checked = true;
        for (const archivo of fila.querySelectorAll('input[type=file]')) {
            archivo.value = '';
        }
        fila.hidden = true;
        grupo.querySelector(':scope > [data-agregar]').focus();
    }
    actualizarBotones(grupo);
});
