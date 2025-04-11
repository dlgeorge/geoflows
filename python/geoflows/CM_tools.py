def CM_velocity(X,Y,H,HU,HV,HM,P,ETA)
"""
return array [cmv_x,cmv_y,cmv_z]
"""

B = ETA-H

dx = X[0,1]-X[0,0]
dy = Y[1,0]-Y[0,0]
dA = dx*dy

#import pdb; pdb.set_trace()

nrows=len(X[:,0])
ncols=len(X[0,:])

M0 = 0.0
cm_x0 = 0.0
cm_y0 = 0.0
cm_z0 = 0.0

for i in xrange(1,nrows-1) :
    for j in xrange(1,ncols-1) :
        x =  X[i,j]
        y =  Y[i,j]
        h =  H[i,j]
        hu= HU[i,j]
        hv= HV[i,j]
        hm= HM[i,j]
        p =  P[i,j]
        eta=ETA[i,j]
        b = B[i,j]
        rhoh = 2700.*hm + 1100.0*(h-hm)
        M0 = M0 + rhoh*dA
        cm_x0 = cm_x0 + rhoh*x*dA
        cm_y0 = cm_y0 + rhoh*y*dA
        cm_z0 = cm_z0 + 0.5*rhoh*(eta+b)*dA
cm_x0 = cm_x0/M0
cm_y0 = cm_y0/M0
cm_z0 = cm_z0/M0

for i in xrange(1,nrows-1) :
    for j in xrange(1,ncols-1) :
        x =  X[i,j] - cm_x0
        y =  Y[i,j] - cm_y0
        h =  H[i,j]
        hu= HU[i,j]
        hv= HV[i,j]
        hm= HM[i,j]
        p =  P[i,j]
        eta=ETA[i,j]
        b = B[i,j]
        rhoh = 2700.*hm + 1100.0*(h-hm)
        M = M + rhoh*dA
        if (h>=1.e-3):
            cm_x = cm_x + rhoh*x*dA
            cm_y = cm_y + rhoh*y*dA
            cm_z = cm_z + 0.5*rhoh*(eta+b)*dA

        hsurround = H[i,j]+H[i+1,j]+H[i-1,j]+H[i,j-1]+H[i,j+1]
        if (hsurround>=1.e-3):

            if (h>=1.e-3):
                u = hu/h
                v = hv/h
                m = hm/h
                rho = rhoh/h 
            else:
                u = 0.0
                v = 0.0
                m = 0.0
                rho = 0.0 
            #left values ----------------------
            hL =  H[i,j-1]
            huL = HU[i,j-1]
            hvL = HV[i,j-1]
            hmL = HM[i,j-1]
            pL =   P[i,j-1]
            bL =   B[i,j-1]
            etaL=ETA[i,j-1]
            rhohL = 2700.*hmL + 1100.0*(hL-hmL)
            if (hL>=1.e-3):   
                uL=  huL/hL
                vL = hvL/hL
                mL=  hmL/hL
                rhoL = rhohL/hL
                tauL = np.sign(uL)*(rhohL*g - pL)*tanphi
            else:
                uL= 0.0
                vL = 0.0
                mL= 0.0
                rhoL = 0.0
                tauL = 0.0
            #---------------------------------------

            #right values---------------------------
            hR =   H[i,j+1]
            huR = HU[i,j+1]
            hvR = HV[i,j+1]
            hmR = HM[i,j+1]
            pR =   P[i,j+1]
            bR =   B[i,j+1]
            etaR = ETA[i,j+1]
            rhohR = 2700.*hmR + 1100.0*(hR-hmR)
            if (hR>=1.e-3):   
                uR = huR/hR
                vR = hvR/hR
                mR = hmR/hR
                rhoR = rhohR/hR
                tauR = np.sign(uR)*(rhohR*g - pR)*tanphi
            else:
                uR= 0.0
                vR = 0.0
                mR= 0.0
                rhoR = 0.0
                tauR = 0.0
            #----------------------------------------------

            #top values---------------------------
            hT =   H[i+1,j]
            huT = HU[i+1,j]
            hvT = HV[i+1,j]
            hmT = HM[i+1,j]
            pT =   P[i+1,j]
            bT =   B[i+1,j]
            etaT=ETA[i+1,j]
            rhohT = 2700.*hmT + 1100.0*(hT-hmT)
            if (hT>=1.e-3):   
                uT = huT/hT
                vT = hvT/hT
                mT = hmT/hT
                rhoT = rhohT/hT
                tauT = np.sign(vT)*(rhohT*g - pT)*tanphi
            else:
                uT= 0.0
                vT = 0.0
                mT= 0.0
                rhoT = 0.0
                tauT = 0.0
            #----------------------------------------------    
                    
            #bottom values---------------------------
            hB =   H[i-1,j]
            huB = HU[i-1,j]
            hvB = HV[i-1,j]
            hmB = HM[i-1,j]
            pB =   P[i-1,j]
            bB =   B[i-1,j]
            etaB=ETA[i-1,j]
            rhohB = 2700.*hmB + 1100.0*(hB-hmB)
            if (hB>=1.e-3):   
                uB = huB/hB
                vB = hvB/hB
                mB = hmB/hB
                rhoB = rhohB/hB
                tauB = np.sign(vB)*(rhohB*g - pB)*tanphi
            else:
                uB= 0.0
                vB = 0.0
                mB= 0.0
                rhoB = 0.0
                tauB = 0.0
            #----------------------------------------------    
            hu_x =   (huR - huL)/(2.0*dx)
            hv_y =  (hvT - hvB)/(2.0*dy)
            rhoh_x = (rhohR-rhohL)/(2.0*dx)
            rhoh_y = (rhohT-rhohB)/(2.0*dy)
            hurho_x = (huR*rhoR - huL*rhoL)/(2.0*dx)
            hvrho_y = (hvT*rhoT - hvB*rhoB)/(2.0*dy)
            hrho_t = -(hurho_x + hvrho_y)
            h_t =  -(hu_x + hv_y)

            b_xx = (bR - 2.0*b + bL)/(dx**2)
            b_yy = (bT - 2.0*b + bB)/(dy**2)
            b_x = (bR-bL)/(2.0*dx)
            b_y = (bT-bB)/(2.0*dy)
                
            fu_xx = (rhoR*(0.5*g*hR**2 + hR*uR**2) - 2.0*rho*(0.5*g*h**2 + h*u**2) + rhoL*(0.5*g*hL**2 + hL*uL**2))/(dx**2)
            fv_yy = (rhoT*(0.5*g*hT**2 + hT*uT**2) - 2.0*rho*(0.5*g*h**2 + h*u**2) + rhoB*(0.5*g*hB**2 + hB*uB**2))/(dy**2)

            tau_x = (tauR-tauL)/(2.0*dx)
            tau_y = (tauT-tauB)/(2.0*dy)
                
            h_TR = H[i+1,j+1]
            if (h_TR>1.e-3):
                huv_TR = HU[i+1,j+1]*HV[i+1,j+1]/h_TR
            else:
                huv_TR = 0.0

            h_TL = H[i+1,j-1]
            if (h_TL>1.e-3):
                huv_TL = HU[i+1,j-1]*HV[i+1,j-1]/h_TL
            else:
                huv_TL = 0.0

            h_BR = H[i-1,j+1]
            if (h_BR>1.e-3):
                huv_BR = HU[i-1,j+1]*HV[i-1,j+1]/h_BR
            else:
                huv_BR = 0.0

            h_BL = H[i-1,j-1]
            if (h_BL>1.e-3):
                huv_BL = HU[i-1,j-1]*HV[i-1,j-1]/h_BL
            else:
                huv_BL = 0.0

            huv_xy = (((huv_TR - huv_TL)/(2.0*dx)) - ((huv_BR - huv_BL)/(2.0*dx)))/(2.0*dy)

            rhoh_tt = fu_xx + fv_yy + 2.0*rho*huv_xy + g*rhoh*b_xx + g*rhoh_x*b_x + g*rhoh*b_yy + g*rhoh_y*b_y + tau_x + tau_y

            rho_c = 2700*0.62 + 1100*0.38
            cmv_x = cmv_x + hrho_t*x*dA/M0 #rho_c*h_t*x*dA
            cmv_y = cmv_y + hrho_t*y*dA/M0 #rho_c*h_t*y*dA
            cmv_z = cmv_z + hrho_t*eta*dA/M0 #rho_c*h_t*eta*dA

            cma_x = cma_x + rhoh_tt*y*dA
            cma_y = cma_y + rhoh_tt*y*dA
            cma_z = cma_z + (rhoh_tt*eta + hrho_t*h_t)*dA

    cvm = [cmv_x,cmv_y,cmv_z]
    return cvm