const selectorColor = document.querySelector('#color-texto-personal');
const restaurarColor = document.querySelector('#restaurar-color-personal');
const claveColor = 'sacmin.colorTexto';
const estiloRaiz = document.documentElement.style;

function aplicarColorPersonal(color) {
    if (/^#[0-9a-f]{6}$/i.test(color)) {
        selectorColor.value = color;
        estiloRaiz.setProperty('--color-texto-personal', color);
    } else {
        selectorColor.value = selectorColor.defaultValue;
        estiloRaiz.removeProperty('--color-texto-personal');
    }
}

try {
    aplicarColorPersonal(localStorage.getItem(claveColor));
} catch {
    aplicarColorPersonal(null);
}

selectorColor.addEventListener('input', () => aplicarColorPersonal(selectorColor.value));
selectorColor.addEventListener('change', () => {
    aplicarColorPersonal(selectorColor.value);
    try {
        localStorage.setItem(claveColor, selectorColor.value);
    } catch {
        // El color sigue aplicado durante esta visita.
    }
});

restaurarColor.addEventListener('click', () => {
    aplicarColorPersonal(null);
    try {
        localStorage.removeItem(claveColor);
    } catch {
        // Se recuperó el color del sitio en esta página.
    }
});
