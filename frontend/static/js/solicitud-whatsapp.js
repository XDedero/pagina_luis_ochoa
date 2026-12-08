const casillaWhatsapp = document.querySelector('#id_recibir_whatsapp');
const campoWhatsapp = document.querySelector('[data-whatsapp-campo]');

if (casillaWhatsapp && campoWhatsapp) {
    const numeroWhatsapp = campoWhatsapp.querySelector('input');
    const mostrarNumero = () => {
        campoWhatsapp.hidden = !casillaWhatsapp.checked;
        numeroWhatsapp.disabled = !casillaWhatsapp.checked;
        numeroWhatsapp.required = casillaWhatsapp.checked;
    };

    casillaWhatsapp.addEventListener('change', mostrarNumero);
    window.addEventListener('pageshow', mostrarNumero);
    mostrarNumero();
}

const botonCopiar = document.querySelector('[data-copiar-whatsapp]');

if (botonCopiar) {
    const numero = document.querySelector('[data-numero-whatsapp]');
    const estado = document.querySelector('[data-estado-whatsapp]');

    botonCopiar.hidden = false;
    botonCopiar.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(numero.textContent.trim());
            estado.textContent = 'Número copiado.';
        } catch {
            const seleccion = window.getSelection();
            const rango = document.createRange();
            rango.selectNodeContents(numero);
            seleccion.removeAllRanges();
            seleccion.addRange(rango);
            estado.textContent = 'Número seleccionado. Puedes copiarlo manualmente.';
        }
    });
}
