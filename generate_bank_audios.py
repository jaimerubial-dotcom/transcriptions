"""
Script para generar audios MP4 simulados de conversaciones bancarias
Genera conversaciones en inglés y español sobre diferentes temas bancarios
"""

import os
import random
from datetime import datetime
from pathlib import Path

# Transcripciones de conversaciones bancarias
CONVERSATIONS = {
    "onboarding": {
        "en": [
            {
                "title": "New Client Onboarding - Investment Account",
                "transcript": """Banker: Good morning, thank you for choosing our bank. My name is Sarah, and I'll be helping you open your account today. How can I assist you?

Client: Hi Sarah, I'm interested in opening an investment account. I've been saving for retirement and want to explore my options.

Banker: Excellent! We have several investment account options. First, let me gather some information. What's your full name and date of birth?

Client: My name is Michael Johnson, and I was born on March 15th, 1985.

Banker: Thank you, Michael. Do you have a government-issued ID with you today?

Client: Yes, I have my driver's license right here.

Banker: Perfect. Now, what's your current employment status and annual income range?

Client: I'm currently employed full-time as a software engineer, and my annual income is between 75,000 and 100,000 dollars.

Banker: Great. For investment accounts, we'll need to verify your identity and complete a risk assessment questionnaire. Are you familiar with investment risks?

Client: Yes, I understand that investments carry risk, and I'm comfortable with moderate risk levels.

Banker: That's good to hear. We'll set up your account with online banking access. You'll receive your account details via email within 24 hours. Is there anything else you'd like to know?

Client: What are the fees associated with this account?

Banker: Our investment accounts have a monthly maintenance fee of $10, which is waived if you maintain a minimum balance of $5,000. There are also trading fees of $4.95 per transaction.

Client: That sounds reasonable. I think I'm ready to proceed.

Banker: Wonderful! Let me process your application now. It should take about 10 minutes."""
            },
            {
                "title": "New Client Onboarding - Business Account",
                "transcript": """Banker: Hello, welcome to First National Bank. I'm David, and I understand you're interested in opening a business account?

Client: Yes, that's correct. I'm starting a new consulting business and need a business checking account.

Banker: Congratulations on your new venture! What's the legal name of your business?

Client: It's called Tech Solutions Consulting LLC.

Banker: Perfect. Do you have your business registration documents and EIN number?

Client: Yes, I have the articles of incorporation and my EIN certificate right here.

Banker: Excellent. What type of business activities will you be conducting?

Client: I'll be providing IT consulting services to small and medium-sized businesses.

Banker: I see. For business accounts, we require a minimum opening deposit of $500. What's your expected monthly transaction volume?

Client: I'm expecting around 50 to 100 transactions per month initially.

Banker: Based on that, I'd recommend our Business Basic account, which includes 200 free transactions per month. After that, it's 50 cents per transaction.

Client: That works for me. What about online banking and mobile app access?

Banker: Yes, both are included at no additional cost. You'll also get a business debit card and checkbook. Shall we proceed with the account setup?

Client: Yes, let's do it."""
            },
            {
                "title": "New Client Onboarding - Savings Account",
                "transcript": """Banker: Good afternoon! How can I help you today?

Client: Hi, I'd like to open a savings account. I'm looking for something with a good interest rate.

Banker: Absolutely! We have several savings account options. Are you looking for a personal savings account?

Client: Yes, it's for personal use. I want to save for a down payment on a house.

Banker: That's a great goal! Our High-Yield Savings Account currently offers 4.5% APY. What's your name, please?

Client: My name is Emily Rodriguez.

Banker: Nice to meet you, Emily. Do you have a valid ID with you?

Client: Yes, here's my passport.

Banker: Thank you. What's your current address and phone number?

Client: I live at 1234 Oak Street, Apartment 5B, and my phone number is 555-0123.

Banker: Perfect. What's your email address for account communications?

Client: It's emily.rodriguez@email.com.

Banker: Great. For this account, the minimum opening deposit is $100. How much would you like to deposit today?

Client: I can deposit $2,000 today.

Banker: Excellent! You'll start earning interest immediately. The account has no monthly fees if you maintain a minimum balance of $500. Would you like to set up automatic transfers?

Client: Yes, I'd like to transfer $200 from my checking account every month.

Banker: Perfect! I can set that up for you. Your account will be active immediately, and you'll receive your account number and online banking credentials within 24 hours. Anything else?

Client: No, that's everything. Thank you so much!

Banker: You're very welcome! Have a great day!"""
            }
        ],
        "es": [
            {
                "title": "Onboarding Nuevo Cliente - Cuenta de Ahorros",
                "transcript": """Banquero: Buenos días, bienvenido a nuestro banco. Soy Carlos, ¿en qué puedo ayudarle hoy?

Cliente: Hola, estoy interesado en abrir una cuenta de ahorros. Quiero empezar a ahorrar para el futuro.

Banquero: Excelente decisión. Tenemos varias opciones de cuentas de ahorros. Primero, necesito algunos datos personales. ¿Cuál es su nombre completo?

Cliente: Mi nombre es Juan Pérez Martínez.

Banquero: Mucho gusto, Juan. ¿Tiene una identificación oficial con usted?

Cliente: Sí, aquí está mi cédula de identidad.

Banquero: Perfecto. ¿Cuál es su fecha de nacimiento y su dirección actual?

Cliente: Nací el 20 de mayo de 1990, y vivo en la Avenida Principal número 456, apartamento 12.

Banquero: Gracias. ¿Cuál es su número de teléfono y correo electrónico?

Cliente: Mi teléfono es 555-1234 y mi correo es juan.perez@email.com.

Banquero: Excelente. Para abrir una cuenta de ahorros, necesitamos un depósito inicial mínimo de 100 dólares. ¿Cuánto desea depositar hoy?

Cliente: Puedo depositar 1,500 dólares hoy.

Banquero: Perfecto. Esta cuenta tiene una tasa de interés del 4% anual. No hay comisiones mensuales si mantiene un saldo mínimo de 500 dólares. ¿Le gustaría configurar transferencias automáticas?

Cliente: Sí, me gustaría transferir 300 dólares cada mes desde mi cuenta corriente.

Banquero: Muy bien, puedo configurar eso para usted. Su cuenta estará activa de inmediato y recibirá sus credenciales de banca en línea por correo electrónico. ¿Algo más?

Cliente: No, eso es todo. Muchas gracias.

Banquero: De nada, que tenga un excelente día!"""
            },
            {
                "title": "Onboarding Nuevo Cliente - Cuenta Corriente",
                "transcript": """Banquero: Hola, ¿cómo puedo ayudarle?

Cliente: Quiero abrir una cuenta corriente. Acabo de conseguir un nuevo trabajo y necesito una cuenta para recibir mi salario.

Banquero: Perfecto, puedo ayudarle con eso. Mi nombre es María González. ¿Cuál es su nombre completo?

Cliente: Soy Ana López Sánchez.

Banquero: Mucho gusto, Ana. ¿Tiene documentos de identificación?

Cliente: Sí, aquí está mi pasaporte y una copia de mi contrato de trabajo.

Banquero: Excelente. ¿Cuál es su dirección de residencia?

Cliente: Vivo en Calle 45 número 789, segundo piso.

Banquero: Gracias. ¿Cuál es su número de teléfono y correo electrónico?

Cliente: Mi teléfono es 555-5678 y mi correo es ana.lopez@email.com.

Banquero: Perfecto. Para cuentas corrientes, ofrecemos una tarjeta de débito sin costo y acceso a banca en línea y móvil. ¿Cuánto desea depositar para abrir la cuenta?

Cliente: Puedo depositar 500 dólares hoy.

Banquero: Excelente. La cuenta no tiene comisiones mensuales si mantiene un saldo mínimo de 300 dólares o recibe depósitos directos de nómina. ¿Su empleador hace depósitos directos?

Cliente: Sí, mi empleador hace depósitos directos.

Banquero: Perfecto, entonces no habrá comisiones. Su cuenta estará lista en unos minutos. ¿Algo más?

Cliente: ¿Puedo obtener una tarjeta de débito hoy?

Banquero: Sí, podemos emitir una tarjeta temporal hoy, y recibirá su tarjeta permanente por correo en 7 a 10 días hábiles.

Cliente: Perfecto, eso es todo. Gracias.

Banquero: De nada, que tenga un excelente día!"""
            }
        ]
    },
    "transfers": {
        "en": [
            {
                "title": "Client Transfer - International Wire",
                "transcript": """Agent: Thank you for calling First National Bank. This is Lisa speaking. How can I assist you today?

Client: Hi, I need to make an international wire transfer to my business partner in the United Kingdom.

Agent: I can help you with that. First, I'll need to verify your identity. Can you please provide your account number and the last four digits of your social security number?

Client: My account number is 123456789, and the last four digits are 5678.

Agent: Thank you. Now, for the wire transfer, I'll need the recipient's bank details. Do you have the SWIFT code and account number?

Client: Yes, the SWIFT code is CHASGB2L, and the account number is GB82 WEST 1234 5698 7654 32.

Agent: Perfect. What's the recipient's name and address?

Client: The recipient is John Smith, and the address is 10 Downing Street, London, UK.

Agent: And how much would you like to transfer?

Client: I need to transfer 5,000 British pounds.

Agent: I see. The current exchange rate is 1.27 dollars per pound, so that will be approximately 6,350 US dollars. There's a wire transfer fee of $45. The total will be $6,395. Is that correct?

Client: Yes, that's correct. When will the funds be available?

Agent: International wire transfers typically take 2 to 3 business days. The funds should arrive by Wednesday. Would you like to proceed?

Client: Yes, please process the transfer.

Agent: Perfect. Your transfer has been initiated. You'll receive a confirmation email with the transaction reference number. Is there anything else I can help you with?

Client: No, that's everything. Thank you!

Agent: You're welcome! Have a great day!"""
            },
            {
                "title": "Client Transfer - Domestic ACH",
                "transcript": """Agent: Good morning, First National Bank. This is Robert. How may I help you?

Client: Hi, I need to transfer money to my daughter's account at another bank. She's starting college next month.

Agent: I'd be happy to help you set up that transfer. Can I have your account number to verify your identity?

Client: Sure, it's 987654321.

Agent: Thank you. Is this a one-time transfer or would you like to set up recurring transfers?

Client: This is a one-time transfer for now, but I might set up recurring ones later.

Agent: Understood. What's the recipient's bank name and account number?

Client: It's Wells Fargo, and her account number is 5551234567.

Client: And the routing number?

Client: The routing number is 121000248.

Agent: Perfect. How much would you like to transfer?

Client: I want to send $2,500.

Agent: I see. ACH transfers are free and typically take 1 to 2 business days to process. Would you like the transfer to go through today?

Client: Yes, please process it today.

Agent: Done! The transfer has been initiated. Your daughter should see the funds in her account by Tuesday. You'll receive a confirmation email shortly. Anything else?

Client: No, that's all. Thank you so much!

Agent: You're welcome! Best of luck to your daughter in college!"""
            }
        ],
        "es": [
            {
                "title": "Transferencia Cliente - Transferencia Nacional",
                "transcript": """Agente: Buenos días, Banco Nacional. Soy Patricia, ¿en qué puedo ayudarle?

Cliente: Hola, necesito hacer una transferencia a otra cuenta bancaria.

Agente: Con gusto le ayudo. Primero necesito verificar su identidad. ¿Puede proporcionarme su número de cuenta?

Cliente: Sí, mi número de cuenta es 456789123.

Agente: Gracias. ¿A qué banco desea hacer la transferencia?

Cliente: Es al Banco del Sur, cuenta número 789456123.

Agente: Perfecto. ¿Cuál es el número de ruta del banco?

Cliente: El número de ruta es 021000021.

Agente: Gracias. ¿Cuánto desea transferir?

Cliente: Quiero transferir 1,200 dólares.

Agente: Entendido. Las transferencias ACH nacionales son gratuitas y toman de 1 a 2 días hábiles. ¿Desea procesar la transferencia hoy?

Cliente: Sí, por favor procésela hoy.

Agente: Perfecto. La transferencia ha sido iniciada. El destinatario debería recibir los fondos para el martes. ¿Algo más en lo que pueda ayudarle?

Cliente: No, eso es todo. Muchas gracias.

Agente: De nada, que tenga un buen día!"""
            },
            {
                "title": "Transferencia Cliente - Pago de Factura",
                "transcript": """Agente: Hola, gracias por llamar. Soy Miguel, ¿cómo puedo ayudarle?

Cliente: Necesito hacer un pago de una factura grande. Es para mi negocio.

Agente: Claro, puedo ayudarle con eso. ¿Tiene el número de cuenta del proveedor?

Cliente: Sí, es cuenta 321654987 en el Banco Comercial.

Agente: Perfecto. ¿Cuál es el monto del pago?

Cliente: Son 8,500 dólares.

Agente: Entendido. ¿Es un pago único o recurrente?

Cliente: Es un pago único por ahora.

Agente: Muy bien. La transferencia se procesará en 1 a 2 días hábiles. ¿Desea que la procese ahora?

Cliente: Sí, por favor.

Agente: Perfecto, la transferencia ha sido iniciada. Recibirá una confirmación por correo electrónico. ¿Algo más?

Cliente: No, eso es todo. Gracias.

Agente: De nada, que tenga un excelente día!"""
            }
        ]
    },
    "activity_report": {
        "en": [
            {
                "title": "Banker Activity Report - Investment Consultation",
                "transcript": """Banker: Good afternoon, Mr. Thompson. Thank you for coming in today. I understand you'd like to discuss your investment portfolio?

Client: Yes, I've been thinking about diversifying my investments. I currently have most of my money in stocks, and I'm concerned about market volatility.

Banker: That's a very valid concern. Let me review your current portfolio. I see you have about $250,000 invested primarily in technology stocks. Have you considered adding bonds or real estate investment trusts to your portfolio?

Client: I haven't really looked into those options. What would you recommend?

Banker: Based on your risk tolerance and investment goals, I'd suggest allocating 60% to stocks, 30% to bonds, and 10% to alternative investments like REITs. This would provide better diversification and reduce overall portfolio risk.

Client: That makes sense. How would I go about rebalancing?

Banker: We can start by moving some funds from your current stock positions into a bond fund. I'd recommend our Intermediate-Term Bond Fund, which has a strong track record and low fees.

Client: Okay, let's start with that. How much should I move initially?

Banker: I'd suggest starting with $50,000 to see how you feel about the allocation. We can adjust as needed. Would you like me to prepare the paperwork?

Client: Yes, please. And can you send me a summary of this conversation?

Banker: Absolutely. I'll prepare an activity report with our discussion points and recommendations, and email it to you by end of day today.

Client: Perfect. Thank you for your time.

Banker: My pleasure. I'll follow up with you next week to see how you're feeling about the changes."""
            },
            {
                "title": "Banker Activity Report - Mortgage Consultation",
                "transcript": """Banker: Hello, Mrs. Anderson. I understand you're interested in exploring mortgage options for a new home?

Client: Yes, my husband and I are looking to buy our first home. We've found a house we love, but we're not sure about financing options.

Banker: Congratulations on finding a home! That's exciting. Let me ask you a few questions to understand your situation better. What's the purchase price of the home?

Client: The asking price is $350,000.

Banker: I see. And do you have a down payment saved?

Client: We have about $70,000 saved, which is 20% of the purchase price.

Banker: Excellent! That's a great down payment. With 20% down, you'll avoid private mortgage insurance, which will save you money. What's your combined annual income?

Client: Together, we make about $120,000 per year.

Banker: Perfect. Based on your income and down payment, you should qualify for a conventional mortgage. I can offer you a 30-year fixed-rate mortgage at 6.5% APR, or a 15-year fixed-rate at 6.0% APR. The 15-year would have higher monthly payments but save you significant interest over the life of the loan.

Client: I think we'd prefer the 30-year option for lower monthly payments. What would that be?

Banker: With a 30-year mortgage at 6.5%, your monthly payment would be approximately $1,770, including principal, interest, taxes, and insurance.

Client: That's within our budget. What's the next step?

Banker: I'll need to collect some documentation from you - pay stubs, tax returns, bank statements, and employment verification. Once I have that, I can get you pre-approved within 2 to 3 business days.

Client: Great. I'll gather those documents and bring them in this week.

Banker: Perfect. I'll prepare an activity report summarizing our discussion and the mortgage options available to you. You'll receive it via email today.

Client: Thank you so much for your help!

Banker: You're very welcome. I look forward to helping you get into your new home!"""
            }
        ],
        "es": [
            {
                "title": "Reporte de Actividad Banquero - Consulta de Crédito",
                "transcript": """Banquero: Buenos días, Sr. García. Gracias por venir. Entiendo que está interesado en obtener un préstamo personal?

Cliente: Sí, necesito un préstamo para renovar mi casa. Estoy pensando en pedir alrededor de 25,000 dólares.

Banquero: Perfecto. Primero, déjeme entender su situación financiera. ¿Cuál es su ingreso mensual actual?

Cliente: Gano aproximadamente 4,500 dólares al mes después de impuestos.

Banquero: Muy bien. ¿Cuánto tiempo ha estado en su trabajo actual?

Cliente: Llevo trabajando en la misma empresa por 8 años.

Banquero: Excelente, eso muestra estabilidad. ¿Tiene otras deudas actualmente?

Cliente: Tengo una tarjeta de crédito con un saldo de 3,000 dólares y un préstamo de auto que me quedan 12 meses.

Banquero: Entiendo. Basado en su perfil, puedo ofrecerle un préstamo personal de 25,000 dólares con una tasa de interés del 8.5% anual, a pagar en 60 meses. El pago mensual sería de aproximadamente 513 dólares.

Cliente: Eso suena razonable. ¿Qué documentos necesito?

Banquero: Necesitaré sus últimas tres nóminas, estados de cuenta bancarios de los últimos 3 meses, y una copia de su identificación. ¿Puede traerlos esta semana?

Cliente: Sí, puedo traerlos mañana.

Banquero: Perfecto. Una vez que tenga los documentos, puedo procesar su solicitud y tener una respuesta en 2 a 3 días hábiles. Prepararé un reporte de actividad con todos los detalles de nuestra conversación y se lo enviaré por correo.

Cliente: Excelente, muchas gracias.

Banquero: De nada, que tenga un buen día!"""
            },
            {
                "title": "Reporte de Actividad Banquero - Planificación Financiera",
                "transcript": """Banquero: Hola, Sra. Martínez. Gracias por agendar esta cita. Entiendo que quiere revisar su planificación financiera para la jubilación?

Cliente: Sí, tengo 45 años y quiero asegurarme de que estoy en el camino correcto para mi jubilación.

Banquero: Excelente que esté pensando en esto ahora. Déjeme revisar su situación actual. ¿Cuánto tiene ahorrado actualmente para la jubilación?

Cliente: Tengo aproximadamente 150,000 dólares en mi cuenta 401(k) y unos 30,000 dólares en una cuenta de ahorros.

Banquero: Muy bien. ¿Cuánto está contribuyendo actualmente a su 401(k)?

Cliente: Estoy contribuyendo el 6% de mi salario, y mi empleador hace un match del 3%.

Banquero: Eso es bueno, pero podría ser mejor. Para alguien de su edad, recomendaría aumentar su contribución al 10% o más si es posible. También debería considerar abrir una cuenta IRA para maximizar sus ahorros con ventajas fiscales.

Cliente: ¿Cuánto debería tener ahorrado a mi edad?

Banquero: Una regla general es tener el equivalente a 3 veces su salario anual a los 40 años, y usted está cerca de eso. Para los 50, el objetivo sería 6 veces su salario. Con los ajustes que le sugiero, debería poder alcanzar ese objetivo.

Cliente: Entiendo. ¿Puede ayudarme a configurar una cuenta IRA?

Banquero: Absolutamente. Puedo ayudarle a abrir una cuenta IRA tradicional o Roth, dependiendo de su situación fiscal. Prepararé un reporte detallado con todas nuestras recomendaciones y se lo enviaré por correo hoy.

Cliente: Perfecto, muchas gracias por su ayuda.

Banquero: Es un placer. Programemos una cita de seguimiento en 3 meses para revisar su progreso."""
            }
        ]
    },
    "app_support": {
        "en": [
            {
                "title": "App Support - Login Issues",
                "transcript": """Support: Thank you for calling First National Bank technical support. This is Mark. How can I help you today?

Client: Hi, I'm having trouble logging into the mobile app. It keeps saying my password is incorrect, but I'm sure I'm using the right one.

Support: I understand how frustrating that can be. Let me help you resolve this. First, can you tell me what happens when you try to log in?

Client: I enter my username and password, and then I get an error message saying 'Invalid credentials. Please try again.'

Support: I see. Have you changed your password recently, or is this the first time you're trying to log in on this device?

Client: I changed my password about a week ago, and I've been able to log in before on this phone.

Support: Okay. Sometimes after a password change, you need to log out completely and log back in. Let's try a few things. First, can you completely close the app and reopen it?

Client: Sure, let me do that... Okay, I closed it and reopened it.

Support: Good. Now, try logging in again. If it still doesn't work, we might need to reset your password.

Client: Still getting the same error.

Support: No problem. Let's reset your password. I'll send a password reset link to the email address on file. Can you confirm your email address?

Client: It's john.smith@email.com.

Support: Perfect. I've sent the reset link. You should receive it within the next few minutes. Once you click the link, you'll be able to create a new password. After that, try logging in again.

Client: Okay, I'll do that. Is there anything else I should know?

Support: After you reset your password, you might need to set up two-factor authentication again if you had it enabled. Also, make sure your app is updated to the latest version.

Client: Got it. Thank you for your help!

Support: You're welcome! If you have any other issues, feel free to call us back. Have a great day!"""
            },
            {
                "title": "App Support - Transaction Not Showing",
                "transcript": """Support: Hello, this is First National Bank support. My name is Jennifer. How can I assist you?

Client: Hi, I made a deposit this morning through the mobile app, but it's not showing up in my account balance.

Support: I'm sorry to hear that. Let me help you with that. Can you tell me when you made the deposit?

Client: It was around 9:30 this morning. I deposited a check for $500 using the mobile deposit feature.

Support: I see. Mobile check deposits typically take 1 to 2 business days to process and appear in your account. However, let me check your account to see if there's any pending transaction.

Client: Okay, that would be great.

Support: I can see the deposit in our system. It's currently pending verification. The check is being processed, and the funds should be available by tomorrow morning. You should see a pending transaction in your account.

Client: Oh, I see. So it's normal for it to take a day or two?

Support: Yes, absolutely. For mobile check deposits, we need to verify the check, which usually takes 1 to 2 business days. For amounts over $200, it might take an additional day. Your $500 deposit should be available by tomorrow.

Client: That makes sense. Is there a way to see pending transactions in the app?

Support: Yes, if you go to your account summary, you should see a section for pending transactions. The deposit should be listed there with a 'Pending' status.

Client: Perfect, I found it. Thank you so much!

Support: You're very welcome! Is there anything else I can help you with today?

Client: No, that's everything. Thanks again!

Support: Have a great day!"""
            }
        ],
        "es": [
            {
                "title": "Soporte App - Problemas de Transferencia",
                "transcript": """Soporte: Buenos días, soporte técnico del Banco Nacional. Soy Laura, ¿cómo puedo ayudarle?

Cliente: Hola, intenté hacer una transferencia a través de la aplicación móvil, pero me da un error.

Soporte: Entiendo, le ayudo a resolverlo. ¿Qué mensaje de error le aparece exactamente?

Cliente: Dice 'Error al procesar la transacción. Por favor, intente más tarde.'

Soporte: Veo. ¿Está intentando transferir a una cuenta propia o a otra persona?

Cliente: Es a mi propia cuenta en otro banco. Ya he hecho transferencias antes sin problemas.

Soporte: Entiendo. A veces esto puede pasar si hay un problema temporal con la conexión. Primero, ¿puede verificar que tiene conexión a internet estable?

Cliente: Sí, mi conexión está bien.

Soporte: Perfecto. Ahora, ¿puede cerrar completamente la aplicación y volver a abrirla?

Cliente: Sí, déjeme hacerlo... Ya la cerré y la abrí de nuevo.

Soporte: Bien. Ahora intente hacer la transferencia nuevamente. Si aún no funciona, puede ser que necesitemos verificar algunos datos de la cuenta destino.

Cliente: Déjeme intentar... Sigue dando el mismo error.

Soporte: No hay problema. Vamos a verificar los datos de la cuenta destino. ¿Puede confirmarme el número de cuenta y el banco al que está intentando transferir?

Cliente: Es al Banco del Sur, cuenta 789456123, número de ruta 021000021.

Soporte: Perfecto, esos datos están correctos en nuestro sistema. A veces hay mantenimiento programado que puede causar estos errores. ¿Puede intentar nuevamente en una hora? Si el problema persiste, podemos procesar la transferencia por teléfono.

Cliente: Está bien, intentaré más tarde. Gracias por su ayuda.

Soporte: De nada. Si el problema continúa, no dude en llamarnos. Que tenga un buen día!"""
            },
            {
                "title": "Soporte App - Problemas con Notificaciones",
                "transcript": """Soporte: Hola, gracias por llamar. Soy Carlos del soporte técnico. ¿En qué puedo ayudarle?

Cliente: Hola, no estoy recibiendo notificaciones de la aplicación móvil cuando tengo transacciones.

Soporte: Entiendo, eso puede ser molesto. Déjeme ayudarle a configurar las notificaciones. Primero, ¿tiene un iPhone o un Android?

Cliente: Tengo un iPhone.

Soporte: Perfecto. Para iPhone, necesitamos verificar dos cosas: los permisos de la aplicación y la configuración dentro de la app. Primero, vaya a Configuración en su iPhone, luego Notificaciones, y busque nuestra aplicación bancaria. ¿Está activada la opción de permitir notificaciones?

Cliente: Déjeme verificar... Sí, está activada.

Soporte: Bien. Ahora, dentro de la aplicación bancaria, vaya a Configuración y luego a Notificaciones. ¿Tiene activadas las notificaciones push?

Cliente: Déjeme revisar... No, parece que no están activadas. Ah, ya las activé.

Soporte: Excelente. Ahora debería recibir notificaciones. También puede personalizar qué tipo de notificaciones quiere recibir: transacciones, depósitos, retiros, etc.

Cliente: Perfecto, ya configuré todo. ¿Cuánto tiempo tarda en empezar a funcionar?

Soporte: Debería funcionar de inmediato. La próxima vez que tenga una transacción, debería recibir una notificación. Si no la recibe en las próximas 24 horas, por favor llámenos de nuevo.

Cliente: Perfecto, muchas gracias por su ayuda.

Soporte: De nada, que tenga un excelente día!"""
            }
        ]
    },
    "regulatory": {
        "en": [
            {
                "title": "Regulatory Documentation - KYC Update",
                "transcript": """Banker: Good morning, this is First National Bank compliance department. I'm calling regarding your account. My name is Susan.

Client: Good morning, Susan. What's this about?

Banker: We're conducting a routine Know Your Customer review, and we need to update some information on your account. This is a regulatory requirement.

Client: Okay, what information do you need?

Banker: First, I need to verify your identity. Can you please provide your full name and date of birth?

Client: My name is Robert Williams, and I was born on July 22nd, 1978.

Banker: Thank you. Now, I need to verify your current address. Can you confirm the address we have on file?

Client: Sure, it's 456 Main Street, Springfield, Illinois, 62701.

Banker: Perfect, that matches our records. Now, for regulatory purposes, we need to update your employment information. What's your current occupation?

Client: I'm a project manager at a construction company.

Banker: Thank you. And what's the name of the company?

Client: It's ABC Construction Group.

Banker: Great. We also need to know the source of funds for large deposits. Have you made any deposits over $10,000 in the past 6 months?

Client: Yes, I sold my previous house in March and deposited the proceeds, which was about $85,000.

Banker: I see. Do you have documentation of that sale, such as a closing statement?

Client: Yes, I have the closing documents. Should I bring them to a branch?

Banker: Yes, please. You can either bring them to any branch or upload them through our secure document portal. I'll send you a link via email.

Client: Okay, I'll do that this week.

Banker: Perfect. We need these documents within 30 days to remain in compliance. Is there anything else you'd like to know?

Client: No, that's everything. Thank you.

Banker: You're welcome. Have a great day!"""
            },
            {
                "title": "Regulatory Documentation - Tax Information",
                "transcript": """Banker: Hello, this is the tax documentation department. I'm calling regarding your account's tax reporting information.

Client: Hi, what do you need?

Banker: For tax reporting purposes, we need to verify your Social Security Number and ensure we have your correct mailing address for tax documents.

Client: Okay, my Social Security Number is 123-45-6789.

Banker: Thank you. And can you confirm your mailing address for tax documents?

Client: Yes, it's the same as my account address: 789 Oak Avenue, Portland, Oregon, 97201.

Banker: Perfect. Now, we also need to know if you're a US citizen or resident for tax purposes.

Client: Yes, I'm a US citizen.

Banker: Great. One more thing - if you have any foreign accounts with a total value over $10,000, you need to report them. Do you have any foreign bank accounts?

Client: No, I don't have any foreign accounts.

Banker: Perfect. That's all we need for now. You'll receive your tax forms, including 1099-INT for interest earned, by the end of January next year. Is there anything else?

Client: No, that's everything. Thank you.

Banker: You're welcome. Have a great day!"""
            }
        ],
        "es": [
            {
                "title": "Documentación Regulatoria - Actualización KYC",
                "transcript": """Banquero: Buenos días, departamento de cumplimiento del Banco Nacional. Llamo para actualizar información de su cuenta por requisitos regulatorios. Soy María.

Cliente: Buenos días, ¿qué información necesitan?

Banquero: Estamos realizando una revisión rutinaria de Conozca a Su Cliente, y necesitamos actualizar algunos datos. Primero, necesito verificar su identidad. ¿Puede confirmar su nombre completo y fecha de nacimiento?

Cliente: Mi nombre es Luis Hernández, nací el 15 de agosto de 1985.

Banquero: Gracias. Ahora necesito verificar su dirección actual. ¿Puede confirmar la dirección que tenemos en archivo?

Cliente: Sí, es Calle 30 número 567, apartamento 8, Ciudad.

Banquero: Perfecto, coincide con nuestros registros. Para propósitos regulatorios, necesitamos actualizar su información de empleo. ¿Cuál es su ocupación actual?

Cliente: Soy ingeniero de software.

Banquero: Gracias. ¿Y el nombre de la empresa donde trabaja?

Cliente: Trabajo en Tech Solutions S.A.

Banquero: Excelente. También necesitamos conocer el origen de fondos para depósitos grandes. ¿Ha realizado algún depósito mayor a 10,000 dólares en los últimos 6 meses?

Cliente: Sí, recibí una herencia en febrero y deposité 50,000 dólares.

Banquero: Entiendo. ¿Tiene documentación de esa herencia, como documentos legales?

Cliente: Sí, tengo los documentos. ¿Debo llevarlos a una sucursal?

Banquero: Sí, por favor. Puede llevarlos a cualquier sucursal o subirlos a través de nuestro portal seguro de documentos. Le enviaré un enlace por correo.

Cliente: Perfecto, lo haré esta semana.

Banquero: Excelente. Necesitamos estos documentos dentro de 30 días para mantener el cumplimiento. ¿Algo más?

Cliente: No, eso es todo. Gracias.

Banquero: De nada, que tenga un buen día!"""
            },
            {
                "title": "Documentación Regulatoria - Información Fiscal",
                "transcript": """Banquero: Hola, departamento de documentación fiscal. Llamo para verificar la información fiscal de su cuenta.

Cliente: Hola, ¿qué necesitan?

Banquero: Para reportes fiscales, necesitamos verificar su número de identificación fiscal y asegurarnos de que tenemos su dirección correcta para envío de documentos.

Cliente: Mi número de identificación es 123456789.

Banquero: Gracias. ¿Puede confirmar su dirección de correo para documentos fiscales?

Cliente: Sí, es la misma de mi cuenta: Avenida Central 123, apartamento 45.

Banquero: Perfecto. También necesitamos saber si es ciudadano o residente para propósitos fiscales.

Cliente: Sí, soy ciudadano.

Banquero: Excelente. Una cosa más - si tiene cuentas en el extranjero con un valor total mayor a 10,000 dólares, necesita reportarlas. ¿Tiene alguna cuenta bancaria en el extranjero?

Cliente: No, no tengo cuentas en el extranjero.

Banquero: Perfecto. Eso es todo por ahora. Recibirá sus formularios fiscales, incluyendo el 1099-INT por intereses ganados, a finales de enero del próximo año. ¿Algo más?

Cliente: No, eso es todo. Gracias.

Banquero: De nada, que tenga un excelente día!"""
            }
        ]
    }
}


def generate_audio_files():
    """Genera archivos MP4 de audio para todas las conversaciones"""
    
    try:
        from gtts import gTTS
        import subprocess
    except ImportError:
        print("Instalando dependencias necesarias...")
        import subprocess
        import sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "gtts", "pydub", "-q"])
        from gtts import gTTS
        import subprocess
    
    output_dir = Path("audios")
    output_dir.mkdir(exist_ok=True)
    
    file_count = 0
    
    print("Generando archivos de audio MP4...")
    print("=" * 60)
    
    for category, languages in CONVERSATIONS.items():
        for lang, conversations in languages.items():
            for idx, conv in enumerate(conversations, 1):
                title = conv["title"]
                transcript = conv["transcript"]
                
                # Crear nombre de archivo seguro
                safe_title = "".join(c if c.isalnum() or c in (' ', '-', '_') else '' for c in title)
                safe_title = safe_title.replace(' ', '_')
                filename = f"{category}_{lang}_{idx:02d}_{safe_title}.mp3"
                filepath = output_dir / filename
                
                print(f"Generando: {filename}")
                
                try:
                    # Generar audio usando gTTS
                    print(f"  - Creando audio con TTS...")
                    tts = gTTS(text=transcript, lang='en' if lang == 'en' else 'es', slow=False)
                    tts.save(str(filepath))
                    print(f"  - Audio MP3 creado")
                    
                    # Intentar convertir MP3 a MP4 usando ffmpeg
                    mp4_path = filepath.with_suffix('.mp4')
                    print(f"  - Convirtiendo a MP4...")
                    
                    result = subprocess.run(
                        ['ffmpeg', '-i', str(filepath), '-c:a', 'aac', '-b:a', '128k', '-y', str(mp4_path)],
                        capture_output=True,
                        check=False
                    )
                    
                    # Eliminar el archivo MP3 temporal si la conversión fue exitosa
                    if mp4_path.exists() and mp4_path.stat().st_size > 0:
                        filepath.unlink()
                        file_count += 1
                        print(f"  ✓ Creado: {mp4_path.name}")
                    else:
                        # Si ffmpeg falla o no está disponible, renombrar MP3 a MP4
                        # (muchos reproductores pueden reproducir MP3 con extensión MP4)
                        if filepath.exists():
                            mp4_path = filepath.with_suffix('.mp4')
                            filepath.rename(mp4_path)
                            file_count += 1
                            print(f"  ✓ Creado (MP3 como MP4): {mp4_path.name}")
                        else:
                            print(f"  ✗ Error: No se pudo crear el archivo")
                        
                except Exception as e:
                    print(f"  ✗ Error: {e}")
                    import traceback
                    traceback.print_exc()
                    continue
    
    print("=" * 60)
    print(f"Total de archivos generados: {file_count}")
    print(f"Ubicación: {output_dir.absolute()}")
    
    # Listar archivos creados
    if file_count > 0:
        print("\nArchivos creados:")
        for f in sorted(output_dir.glob("*.mp4")):
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"  - {f.name} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    generate_audio_files()

